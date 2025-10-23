#!/usr/bin/env python3
"""
Modern Web Scraper System - FastAPI Backend
现代化网页爬虫系统 - 使用FastAPI构建高性能API
"""

import os
import sys
import yaml
import asyncio
import hashlib
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any

# FastAPI imports
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Rate limiting
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Logging
from loguru import logger

# Add parent directory to path for scraper imports
sys.path.append(str(Path(__file__).parent.parent))

# Import our scraper modules
from scrapers import CompanyScraper, ContactScraper, CompanyDetailScraper

# Load configuration
with open('config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Setup logging
logger.add(
    config['logging']['file'],
    rotation=config['logging']['max_size'],
    retention=config['logging']['backup_count'],
    level=config['logging']['level']
)

# Create FastAPI app
app = FastAPI(
    title="HTML Scraper System",
    description="现代化HTML文件爬取系统 - 支持公司列表、联系人列表、公司详情三种类型",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Setup rate limiter
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Configure CORS
if config['security']['enable_cors']:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config['security']['cors_origins'],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Create necessary directories
Path(config['upload']['upload_folder']).mkdir(exist_ok=True)
Path(config['upload']['output_folder']).mkdir(exist_ok=True)
Path('logs').mkdir(exist_ok=True)

# Response models
class UploadResponse(BaseModel):
    job_id: str
    filename: str
    file_type: str
    status: str = "processing"
    message: str

class ProcessingResult(BaseModel):
    job_id: str
    status: str
    file_type: str
    results: Optional[Dict[str, Any]]
    output_files: Optional[List[str]]
    error: Optional[str]

class JobStatus(BaseModel):
    job_id: str
    status: str  # pending, processing, completed, failed
    progress: int
    message: str
    created_at: datetime
    completed_at: Optional[datetime]

# In-memory job storage (use Redis in production)
jobs_store = {}

def detect_file_type(file_path: Path) -> str:
    """Detect HTML file type based on content"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read(10000)  # Read first 10KB

    # Detection logic
    if 'All companies' in content and '<table' in content:
        return 'companies_list'
    elif 'All contacts' in content and '<table' in content:
        return 'contacts_list'
    elif 'About this company' in content:
        return 'company_detail'
    else:
        return 'unknown'

async def process_html_file(job_id: str, file_path: Path, file_type: str):
    """Process HTML file with appropriate scraper"""
    try:
        logger.info(f"Processing job {job_id}: {file_path.name} as {file_type}")
        jobs_store[job_id]['status'] = 'processing'

        output_dir = Path(config['upload']['output_folder']) / job_id
        output_dir.mkdir(exist_ok=True)

        results = None
        output_files = []

        if file_type == 'companies_list':
            scraper = CompanyScraper(str(file_path))
            df = scraper.scrape()

            if df is not None:
                # Save outputs
                csv_file = output_dir / 'companies.csv'
                excel_file = output_dir / 'companies.xlsx'

                df.to_csv(csv_file, index=False)
                df.to_excel(excel_file, index=False)

                output_files = ['companies.csv', 'companies.xlsx']
                results = {
                    'total_companies': len(df),
                    'columns': list(df.columns),
                    'sample': df.head(5).to_dict('records')
                }

        elif file_type == 'contacts_list':
            scraper = ContactScraper(str(file_path))
            df = scraper.scrape()

            if df is not None:
                csv_file = output_dir / 'contacts.csv'
                excel_file = output_dir / 'contacts.xlsx'

                df.to_csv(csv_file, index=False)
                df.to_excel(excel_file, index=False)

                output_files = ['contacts.csv', 'contacts.xlsx']
                results = {
                    'total_contacts': len(df),
                    'columns': list(df.columns),
                    'sample': df.head(5).to_dict('records')
                }

        elif file_type == 'company_detail':
            scraper = CompanyDetailScraper(str(file_path))
            company_df, contacts_df, deals_df = scraper.scrape()

            # Save three tables
            if company_df is not None:
                company_df.to_csv(output_dir / 'company_info.csv', index=False)
                output_files.append('company_info.csv')

            if contacts_df is not None:
                contacts_df.to_csv(output_dir / 'contacts.csv', index=False)
                output_files.append('contacts.csv')

            if deals_df is not None:
                deals_df.to_csv(output_dir / 'deals.csv', index=False)
                output_files.append('deals.csv')

            # Combined Excel
            excel_file = output_dir / 'company_complete.xlsx'
            with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
                if company_df is not None:
                    company_df.to_excel(writer, sheet_name='Company Info', index=False)
                if contacts_df is not None:
                    contacts_df.to_excel(writer, sheet_name='Contacts', index=False)
                if deals_df is not None:
                    deals_df.to_excel(writer, sheet_name='Deals', index=False)

            output_files.append('company_complete.xlsx')

            results = {
                'company_name': company_df.iloc[0]['Company Name'] if company_df is not None else 'Unknown',
                'total_contacts': len(contacts_df) if contacts_df is not None else 0,
                'total_deals': len(deals_df) if deals_df is not None else 0
            }

        # Update job status
        jobs_store[job_id].update({
            'status': 'completed',
            'results': results,
            'output_files': output_files,
            'completed_at': datetime.now()
        })

        logger.info(f"Job {job_id} completed successfully")

    except Exception as e:
        logger.error(f"Error processing job {job_id}: {str(e)}")
        jobs_store[job_id].update({
            'status': 'failed',
            'error': str(e),
            'completed_at': datetime.now()
        })

@app.get("/")
async def root():
    """API root endpoint"""
    return {
        "message": "HTML Scraper System API",
        "version": "1.0.0",
        "endpoints": {
            "upload": "/upload",
            "status": "/status/{job_id}",
            "download": "/download/{job_id}/{filename}",
            "docs": "/docs"
        }
    }

@app.post("/upload", response_model=UploadResponse)
@limiter.limit(config['security']['rate_limit'])
async def upload_file(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """Upload HTML file for processing"""

    # Validate file extension
    if not any(file.filename.endswith(ext) for ext in config['upload']['allowed_extensions']):
        raise HTTPException(400, f"Invalid file type. Allowed: {config['upload']['allowed_extensions']}")

    # Check file size
    contents = await file.read()
    file_size = len(contents)
    max_size = int(config['upload']['max_file_size'].replace('MB', '')) * 1024 * 1024

    if file_size > max_size:
        raise HTTPException(400, f"File too large. Maximum size: {config['upload']['max_file_size']}")

    # Generate job ID
    job_id = hashlib.md5(f"{file.filename}{datetime.now()}".encode()).hexdigest()

    # Save uploaded file
    upload_path = Path(config['upload']['upload_folder']) / f"{job_id}_{file.filename}"
    with open(upload_path, 'wb') as f:
        f.write(contents)

    # Detect file type
    file_type = detect_file_type(upload_path)

    if file_type == 'unknown':
        os.remove(upload_path)
        raise HTTPException(400, "Unable to detect file type. Please upload a valid Companies, Contacts, or Company Detail HTML file.")

    # Create job record
    jobs_store[job_id] = {
        'job_id': job_id,
        'filename': file.filename,
        'file_type': file_type,
        'status': 'pending',
        'progress': 0,
        'created_at': datetime.now(),
        'completed_at': None
    }

    # Process in background
    background_tasks.add_task(process_html_file, job_id, upload_path, file_type)

    return UploadResponse(
        job_id=job_id,
        filename=file.filename,
        file_type=file_type,
        status="processing",
        message=f"File uploaded successfully. Processing as {file_type}"
    )

@app.get("/status/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str):
    """Get processing job status"""

    if job_id not in jobs_store:
        raise HTTPException(404, "Job not found")

    job = jobs_store[job_id]

    return JobStatus(
        job_id=job['job_id'],
        status=job['status'],
        progress=100 if job['status'] == 'completed' else 50 if job['status'] == 'processing' else 0,
        message=job.get('error', 'Processing...') if job['status'] == 'failed' else 'Completed' if job['status'] == 'completed' else 'Processing...',
        created_at=job['created_at'],
        completed_at=job.get('completed_at')
    )

@app.get("/result/{job_id}")
async def get_result(job_id: str):
    """Get processing results"""

    if job_id not in jobs_store:
        raise HTTPException(404, "Job not found")

    job = jobs_store[job_id]

    if job['status'] != 'completed':
        raise HTTPException(400, f"Job not completed. Current status: {job['status']}")

    return ProcessingResult(
        job_id=job_id,
        status=job['status'],
        file_type=job['file_type'],
        results=job.get('results'),
        output_files=job.get('output_files'),
        error=job.get('error')
    )

@app.get("/download/{job_id}/{filename}")
async def download_file(job_id: str, filename: str):
    """Download processed file"""

    if job_id not in jobs_store:
        raise HTTPException(404, "Job not found")

    file_path = Path(config['upload']['output_folder']) / job_id / filename

    if not file_path.exists():
        raise HTTPException(404, "File not found")

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type='application/octet-stream'
    )

@app.get("/jobs")
async def list_jobs():
    """List all jobs"""
    return {
        "total": len(jobs_store),
        "jobs": [
            {
                "job_id": job['job_id'],
                "filename": job['filename'],
                "file_type": job['file_type'],
                "status": job['status'],
                "created_at": job['created_at']
            }
            for job in jobs_store.values()
        ]
    }

# Mount static files for frontend
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn

    logger.info(f"Starting server on {config['server']['host']}:{config['server']['port']}")

    uvicorn.run(
        "app:app",
        host=config['server']['host'],
        port=config['server']['port'],
        reload=config['server']['debug'],
        workers=config['server']['workers'] if not config['server']['debug'] else 1,
        log_level=config['logging']['level'].lower()
    )