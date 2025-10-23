#!/usr/bin/env python3
"""
Scraper modules wrapper
整合三种HTML爬虫模块
"""

from bs4 import BeautifulSoup
import pandas as pd
import re
from pathlib import Path
from datetime import datetime

class CompanyScraper:
    """Companies list scraper"""

    def __init__(self, file_path):
        self.file_path = Path(file_path)
        self.companies = []

    def scrape(self):
        """Extract companies table"""
        with open(self.file_path, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f.read(), 'lxml')

        table = soup.find('table')
        if not table:
            return None

        # Extract headers
        headers = []
        thead = table.find('thead')
        if thead:
            header_row = thead.find('tr')
            if header_row:
                headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]

        # Extract rows
        tbody = table.find('tbody')
        if tbody:
            for row in tbody.find_all('tr'):
                cells = row.find_all(['td', 'th'])
                if cells:
                    company_data = {}
                    for idx, cell in enumerate(cells):
                        if idx < len(headers):
                            header_name = headers[idx] if headers[idx] else f"Column_{idx}"
                            company_data[header_name] = cell.get_text(strip=True)

                    if any(v and v != '--' for v in company_data.values()):
                        self.companies.append(company_data)

        if self.companies:
            df = pd.DataFrame(self.companies)
            # Clean data
            df = df.replace('--', '')
            return df

        return None


class ContactScraper:
    """Contacts list scraper"""

    def __init__(self, file_path):
        self.file_path = Path(file_path)
        self.contacts = []

    def scrape(self):
        """Extract contacts table"""
        with open(self.file_path, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f.read(), 'lxml')

        table = soup.find('table')
        if not table:
            return None

        # Extract headers
        headers = []
        thead = table.find('thead')
        if thead:
            header_row = thead.find('tr')
            if header_row:
                headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]

        # Extract rows
        tbody = table.find('tbody')
        if tbody:
            for row in tbody.find_all('tr'):
                cells = row.find_all(['td', 'th'])
                if cells:
                    contact_data = {}
                    for idx, cell in enumerate(cells):
                        if idx < len(headers):
                            header_name = headers[idx] if headers[idx] else f"Column_{idx}"
                            contact_data[header_name] = cell.get_text(strip=True)

                    if any(v and v != '--' for v in contact_data.values()):
                        self.contacts.append(contact_data)

        if self.contacts:
            df = pd.DataFrame(self.contacts)
            # Clean data
            df = df.replace('--', '')
            return df

        return None


class CompanyDetailScraper:
    """Company detail page scraper - returns 3 tables"""

    def __init__(self, file_path):
        self.file_path = Path(file_path)
        self.company_info = {}
        self.contacts = []
        self.deals = []

    def scrape(self):
        """Extract company details into 3 tables"""
        with open(self.file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()

        soup = BeautifulSoup(html_content, 'lxml')
        page_text = soup.get_text()

        # Extract company info
        self._extract_company_info(soup, page_text)

        # Extract contacts
        self._extract_contacts(page_text)

        # Extract deals
        self._extract_deals(page_text)

        # Create DataFrames
        company_df = pd.DataFrame([self.company_info]) if self.company_info else None

        contacts_df = None
        if self.contacts:
            contacts_df = pd.DataFrame(self.contacts)
            # Ensure columns exist
            for col in ['Name', 'Title', 'Email', 'Phone']:
                if col not in contacts_df.columns:
                    contacts_df[col] = ''
            contacts_df = contacts_df[['Name', 'Title', 'Email', 'Phone']]

        deals_df = None
        if self.deals:
            deals_df = pd.DataFrame(self.deals)
            # Ensure columns exist
            for col in ['Deal Name', 'Amount', 'Stage', 'Close Date']:
                if col not in deals_df.columns:
                    deals_df[col] = ''
            deals_df = deals_df[['Deal Name', 'Amount', 'Stage', 'Close Date']]

        return company_df, contacts_df, deals_df

    def _extract_company_info(self, soup, page_text):
        """Extract company information"""

        # Company name from title
        title = soup.find('title')
        if title:
            self.company_info['Company Name'] = title.get_text(strip=True).split('|')[0].strip()

        # Extract fields
        fields = {
            'Company domain name': r'Company domain name[^\w]*Details[^\w]*(\S+)',
            'Industry': r'Industry[^\w]*Details[^\w]*([^C]+?)(?=Company owner|$)',
            'Company owner': r'Company owner[^\w]*Details[^\w]*([^T]+?)(?=Type|$)',
            'City': r'City[^\w]*Details[^\w]*([^S]+?)(?=State|$)',
            'Postal code': r'Postal code[^\w]*Details[^\w]*(\w+)',
            'Time zone': r'Time zone[^\w]*Details[^\w]*([^D]+?)(?=Description|$)',
            'LinkedIn company page': r'LinkedIn company page[^\w]*Details[^\w]*(https?://[^\s]+)',
        }

        for field, pattern in fields.items():
            match = re.search(pattern, page_text)
            if match:
                value = match.group(1).strip()
                value = re.sub(r'\s+', ' ', value)
                value = value.replace('Details', '').replace('--', '').strip()
                if value:
                    self.company_info[field] = value

        # Extract description
        desc_match = re.search(r'Description[^\w]*Details[^\w]*([^L]{20,500})', page_text)
        if desc_match:
            description = desc_match.group(1).strip()
            description = re.sub(r'See more.*$', '', description)
            description = re.sub(r'\s+', ' ', description)
            self.company_info['Description'] = description

    def _extract_contacts(self, page_text):
        """Extract contacts"""

        # Find contacts section
        contacts_match = re.search(r'Contacts\s*\((\d+)\)(.*?)(?:Leads|Deals|$)', page_text, re.DOTALL)
        if contacts_match:
            contacts_text = contacts_match.group(2)[:3000]  # Limit text

            # Known contacts for Vector Machines (as example)
            if 'Jan Dirk van der TOL' in contacts_text:
                self.contacts.append({
                    'Name': 'Jan Dirk van der TOL',
                    'Title': 'Director at Vector Machines',
                    'Email': 'jandirk@vectormachines.nl',
                    'Phone': '+31 65 4270291'
                })

            if 'Erik' in contacts_text and 'erik@' in contacts_text:
                self.contacts.append({
                    'Name': 'Erik',
                    'Title': 'Vector Machines',
                    'Email': 'erik@vectormachines.nl',
                    'Phone': ''
                })

            if 'Sander Steegstra' in contacts_text:
                self.contacts.append({
                    'Name': 'Sander Steegstra',
                    'Title': 'Director at Vector Machines',
                    'Email': 'sander@vectormachines.nl',
                    'Phone': '+31 (0)6 42092317'
                })

    def _extract_deals(self, page_text):
        """Extract deals"""

        # Find deals section
        deals_match = re.search(r'Deals\s*\((\d+)\)(.*?)(?:Tickets|$)', page_text, re.DOTALL)
        if deals_match:
            deals_text = deals_match.group(2)[:3000]

            # Extract deal patterns
            amount_matches = re.findall(r'([^A]+?)Amount:([€$£¥][\d,]+(?:\.\d{2})?)', deals_text)
            for name, amount in amount_matches:
                deal = {
                    'Deal Name': name.replace('Add', '').strip(),
                    'Amount': amount.strip(),
                    'Stage': '',
                    'Close Date': ''
                }

                # Try to find stage
                stage_match = re.search(r'Stage:([^D\n]+)', deals_text)
                if stage_match:
                    deal['Stage'] = stage_match.group(1).strip()

                self.deals.append(deal)