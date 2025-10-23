#!/usr/bin/env python3
"""
增量更新版本的后端API
支持浏览器扩展自动上传和数据去重更新
"""

import os
import yaml
import hashlib
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from io import BytesIO

from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import pandas as pd
from loguru import logger
from sqlalchemy import create_engine, Column, String, DateTime, JSON, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

# 加载配置
with open('config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# 数据库配置
Base = declarative_base()
engine = create_engine('sqlite:///scraped_data.db')
SessionLocal = sessionmaker(bind=engine)

# 数据模型
class CompanyRecord(Base):
    __tablename__ = 'companies'

    id = Column(Integer, primary_key=True)
    company_name = Column(String, unique=True, index=True)  # 主键
    domain = Column(String)
    industry = Column(String)
    owner = Column(String)
    city = Column(String)
    postal_code = Column(String)
    data_json = Column(JSON)  # 存储完整数据
    last_updated = Column(DateTime, default=datetime.now)
    source_url = Column(String)

class ContactRecord(Base):
    __tablename__ = 'contacts'

    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, index=True)  # 主键
    name = Column(String)
    phone = Column(String)
    company = Column(String)
    title = Column(String)
    data_json = Column(JSON)
    last_updated = Column(DateTime, default=datetime.now)
    source_url = Column(String)

class DealRecord(Base):
    __tablename__ = 'deals'

    id = Column(Integer, primary_key=True)
    deal_name = Column(String, unique=True, index=True)  # 主键
    company_name = Column(String)
    amount = Column(String)
    stage = Column(String)
    close_date = Column(String)
    data_json = Column(JSON)
    last_updated = Column(DateTime, default=datetime.now)

# 创建表
Base.metadata.create_all(bind=engine)

# FastAPI应用
app = FastAPI(
    title="HTML Scraper Incremental API",
    description="支持增量更新的HTML爬虫API",
    version="2.0.0"
)

# CORS设置 - 允许浏览器扩展访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源（浏览器扩展）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 设置日志
logger.add("logs/incremental.log", rotation="10 MB")

class IncrementalResult(BaseModel):
    """增量更新结果"""
    success: bool
    message: str
    stats: Dict[str, int]
    data: Optional[Dict[str, Any]]

def detect_html_type(html_content: str) -> str:
    """检测HTML类型"""
    if 'All companies' in html_content and '<table' in html_content:
        return 'companies'
    elif 'All contacts' in html_content and '<table' in html_content:
        return 'contacts'
    elif 'About this company' in html_content:
        return 'company_detail'
    return 'unknown'

def process_companies_incremental(html_content: str, db: Session) -> Dict[str, Any]:
    """处理公司列表 - 增量更新"""
    from scrapers import CompanyScraper
    from bs4 import BeautifulSoup

    stats = {'new_records': 0, 'updated_records': 0, 'skipped_records': 0}

    # 创建临时文件
    temp_file = Path(f'/tmp/temp_{datetime.now().timestamp()}.html')
    with open(temp_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    try:
        scraper = CompanyScraper(str(temp_file))
        df = scraper.scrape()

        if df is not None and not df.empty:
            for _, row in df.iterrows():
                company_name = row.get('Company name', '')

                if not company_name or company_name == '--':
                    stats['skipped_records'] += 1
                    continue

                # 查询是否存在
                existing = db.query(CompanyRecord).filter_by(
                    company_name=company_name
                ).first()

                company_data = {
                    'company_name': company_name,
                    'domain': row.get('Company domain name', ''),
                    'industry': row.get('Industry', ''),
                    'owner': row.get('Company owner', ''),
                    'city': row.get('City', ''),
                    'postal_code': row.get('Postal code', ''),
                    'data_json': row.to_dict(),
                    'last_updated': datetime.now()
                }

                if existing:
                    # 更新现有记录
                    for key, value in company_data.items():
                        setattr(existing, key, value)
                    stats['updated_records'] += 1
                else:
                    # 创建新记录
                    new_company = CompanyRecord(**company_data)
                    db.add(new_company)
                    stats['new_records'] += 1

            db.commit()
            stats['total_records'] = len(df)

    finally:
        temp_file.unlink(missing_ok=True)

    return stats

def process_contacts_incremental(html_content: str, db: Session) -> Dict[str, Any]:
    """处理联系人列表 - 增量更新"""
    from scrapers import ContactScraper

    stats = {'new_records': 0, 'updated_records': 0, 'skipped_records': 0}

    temp_file = Path(f'/tmp/temp_{datetime.now().timestamp()}.html')
    with open(temp_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    try:
        scraper = ContactScraper(str(temp_file))
        df = scraper.scrape()

        if df is not None and not df.empty:
            for _, row in df.iterrows():
                email = row.get('Email', '')

                if not email or '@' not in email:
                    stats['skipped_records'] += 1
                    continue

                existing = db.query(ContactRecord).filter_by(email=email).first()

                contact_data = {
                    'email': email,
                    'name': row.get('Name', ''),
                    'phone': row.get('Phone Number', ''),
                    'company': row.get('Primary company', ''),
                    'title': row.get('Title', ''),
                    'data_json': row.to_dict(),
                    'last_updated': datetime.now()
                }

                if existing:
                    for key, value in contact_data.items():
                        setattr(existing, key, value)
                    stats['updated_records'] += 1
                else:
                    new_contact = ContactRecord(**contact_data)
                    db.add(new_contact)
                    stats['new_records'] += 1

            db.commit()
            stats['total_records'] = len(df)

    finally:
        temp_file.unlink(missing_ok=True)

    return stats

def process_company_detail_incremental(html_content: str, db: Session) -> Dict[str, Any]:
    """处理公司详情 - 增量更新"""
    from scrapers import CompanyDetailScraper

    stats = {'new_records': 0, 'updated_records': 0, 'skipped_records': 0}

    temp_file = Path(f'/tmp/temp_{datetime.now().timestamp()}.html')
    with open(temp_file, 'w', encoding='utf-8') as f:
        f.write(html_content)

    try:
        scraper = CompanyDetailScraper(str(temp_file))
        company_df, contacts_df, deals_df = scraper.scrape()

        # 处理公司信息
        if company_df is not None and not company_df.empty:
            company_name = company_df.iloc[0].get('Company Name', '')

            if company_name:
                existing = db.query(CompanyRecord).filter_by(
                    company_name=company_name
                ).first()

                company_data = {
                    'company_name': company_name,
                    'domain': company_df.iloc[0].get('Company domain name', ''),
                    'industry': company_df.iloc[0].get('Industry', ''),
                    'owner': company_df.iloc[0].get('Company owner', ''),
                    'city': company_df.iloc[0].get('City', ''),
                    'postal_code': company_df.iloc[0].get('Postal code', ''),
                    'data_json': company_df.iloc[0].to_dict(),
                    'last_updated': datetime.now()
                }

                if existing:
                    for key, value in company_data.items():
                        setattr(existing, key, value)
                    stats['updated_records'] += 1
                else:
                    new_company = CompanyRecord(**company_data)
                    db.add(new_company)
                    stats['new_records'] += 1

        # 处理联系人
        if contacts_df is not None and not contacts_df.empty:
            for _, contact in contacts_df.iterrows():
                email = contact.get('Email', '')
                if email and '@' in email:
                    existing = db.query(ContactRecord).filter_by(email=email).first()

                    contact_data = {
                        'email': email,
                        'name': contact.get('Name', ''),
                        'phone': contact.get('Phone', ''),
                        'title': contact.get('Title', ''),
                        'company': company_name,
                        'data_json': contact.to_dict(),
                        'last_updated': datetime.now()
                    }

                    if existing:
                        for key, value in contact_data.items():
                            setattr(existing, key, value)
                    else:
                        new_contact = ContactRecord(**contact_data)
                        db.add(new_contact)
                        stats['new_records'] += 1

        # 处理交易
        if deals_df is not None and not deals_df.empty:
            for _, deal in deals_df.iterrows():
                deal_name = deal.get('Deal Name', '')
                if deal_name:
                    existing = db.query(DealRecord).filter_by(deal_name=deal_name).first()

                    deal_data = {
                        'deal_name': deal_name,
                        'company_name': company_name,
                        'amount': deal.get('Amount', ''),
                        'stage': deal.get('Stage', ''),
                        'close_date': deal.get('Close Date', ''),
                        'data_json': deal.to_dict(),
                        'last_updated': datetime.now()
                    }

                    if existing:
                        for key, value in deal_data.items():
                            setattr(existing, key, value)
                    else:
                        new_deal = DealRecord(**deal_data)
                        db.add(new_deal)
                        stats['new_records'] += 1

        db.commit()

    finally:
        temp_file.unlink(missing_ok=True)

    return stats

@app.post("/upload/extension", response_model=IncrementalResult)
async def upload_from_extension(
    file: UploadFile = File(...),
    page_type: str = Form('auto'),
    identifiers: str = Form('{}'),
    incremental: str = Form('true')
):
    """浏览器扩展专用上传端点"""

    # 读取HTML内容
    content = await file.read()
    html_content = content.decode('utf-8')

    # 自动检测或使用指定类型
    if page_type == 'auto':
        detected_type = detect_html_type(html_content)
    else:
        detected_type = page_type

    if detected_type == 'unknown':
        return IncrementalResult(
            success=False,
            message="无法识别页面类型",
            stats={},
            data=None
        )

    # 解析标识信息
    try:
        identifiers_data = json.loads(identifiers)
    except:
        identifiers_data = {}

    # 获取数据库会话
    db = SessionLocal()

    try:
        # 根据类型处理
        if detected_type == 'companies':
            stats = process_companies_incremental(html_content, db)
            message = f"成功处理公司列表"
        elif detected_type == 'contacts':
            stats = process_contacts_incremental(html_content, db)
            message = f"成功处理联系人列表"
        elif detected_type == 'company_detail':
            stats = process_company_detail_incremental(html_content, db)
            message = f"成功处理公司详情"
        else:
            raise ValueError(f"未知类型: {detected_type}")

        logger.info(f"Processed {detected_type}: {stats}")

        return IncrementalResult(
            success=True,
            message=message,
            stats=stats,
            data={
                'type': detected_type,
                'identifiers': identifiers_data
            }
        )

    except Exception as e:
        logger.error(f"Error processing: {str(e)}")
        db.rollback()
        return IncrementalResult(
            success=False,
            message=f"处理错误: {str(e)}",
            stats={},
            data=None
        )

    finally:
        db.close()

@app.get("/data/companies")
async def get_companies(skip: int = 0, limit: int = 100):
    """获取公司数据"""
    db = SessionLocal()
    try:
        companies = db.query(CompanyRecord).offset(skip).limit(limit).all()
        return {
            'total': db.query(CompanyRecord).count(),
            'data': [
                {
                    'company_name': c.company_name,
                    'domain': c.domain,
                    'industry': c.industry,
                    'city': c.city,
                    'last_updated': c.last_updated
                } for c in companies
            ]
        }
    finally:
        db.close()

@app.get("/data/contacts")
async def get_contacts(skip: int = 0, limit: int = 100):
    """获取联系人数据"""
    db = SessionLocal()
    try:
        contacts = db.query(ContactRecord).offset(skip).limit(limit).all()
        return {
            'total': db.query(ContactRecord).count(),
            'data': [
                {
                    'name': c.name,
                    'email': c.email,
                    'phone': c.phone,
                    'company': c.company,
                    'title': c.title,
                    'last_updated': c.last_updated
                } for c in contacts
            ]
        }
    finally:
        db.close()

@app.get("/stats")
async def get_stats():
    """获取统计信息"""
    db = SessionLocal()
    try:
        return {
            'companies': db.query(CompanyRecord).count(),
            'contacts': db.query(ContactRecord).count(),
            'deals': db.query(DealRecord).count(),
            'last_update': db.query(CompanyRecord).order_by(
                CompanyRecord.last_updated.desc()
            ).first().last_updated if db.query(CompanyRecord).count() > 0 else None
        }
    finally:
        db.close()

if __name__ == "__main__":
    import uvicorn

    logger.info("Starting incremental API server...")
    uvicorn.run(
        app,
        host=config['server']['host'],
        port=config['server']['port']
    )