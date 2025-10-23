# Web Scraper System - HTML 爬虫系统

现代化的 HTML 文件爬取系统，支持从 HTML 文件中提取公司列表、联系人列表和公司详情数据，并导出为结构化的 CSV/Excel 格式。

## 目录

- [系统概述](#系统概述)
- [主要特性](#主要特性)
- [技术栈](#技术栈)
- [安装部署](#安装部署)
- [使用指南](#使用指南)
- [API 文档](#api-文档)
- [配置说明](#配置说明)
- [项目结构](#项目结构)
- [开发指南](#开发指南)

---

## 系统概述

本系统提供两种工作模式：

### 1. 标准模式 (app.py)
- 上传 HTML 文件到服务器
- 自动识别文件类型（公司列表/联系人列表/公司详情）
- 异步处理并生成 CSV/Excel 文件
- 支持任务状态查询和文件下载

### 2. 增量更新模式 (app_incremental.py)
- 使用 SQLite 数据库存储数据
- 支持数据去重和增量更新
- 适配浏览器扩展自动上传
- 提供数据查询和统计接口

---

## 主要特性

### 数据提取能力

1. **公司列表提取** (`companies_list`)
   - 公司名称、域名
   - 行业、所有者
   - 城市、邮编
   - 其他自定义字段

2. **联系人列表提取** (`contacts_list`)
   - 姓名、邮箱
   - 电话、职位
   - 所属公司
   - 其他联系信息

3. **公司详情提取** (`company_detail`)
   - 公司基本信息
   - 关联联系人列表
   - 交易记录列表
   - 生成多工作表 Excel 文件

### 系统功能

- ✅ 自动文件类型识别
- ✅ 异步后台处理
- ✅ 任务进度跟踪
- ✅ RESTful API 接口
- ✅ CORS 跨域支持
- ✅ 速率限制保护
- ✅ 日志记录
- ✅ 数据增量更新（增量模式）
- ✅ SQLite 数据持久化（增量模式）

---

## 技术栈

### 后端框架
- **FastAPI** 0.104.1 - 现代高性能 Web 框架
- **Uvicorn** 0.24.0 - ASGI 服务器

### HTML 处理
- **BeautifulSoup4** 4.12.2 - HTML 解析
- **lxml** 4.9.3 - XML/HTML 解析器

### 数据处理
- **Pandas** 2.1.3 - 数据处理和分析
- **OpenPyXL** 3.1.2 - Excel 文件生成

### 数据库（增量模式）
- **SQLAlchemy** - ORM 框架
- **SQLite** - 轻量级数据库

### 安全和限流
- **SlowAPI** 0.1.9 - API 速率限制
- **CORS Middleware** - 跨域资源共享

### 日志
- **Loguru** 0.7.2 - 简洁的日志库

---

## 安装部署

### 环境要求

- Python 3.8+
- pip 包管理器

### 安装步骤

1. **克隆或下载项目**
   ```bash
   cd /home/ubuntu/html_crawl/web_scraper_system
   ```

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **创建必要的目录**
   ```bash
   mkdir -p uploads output logs static
   ```

4. **配置系统**

   编辑 `config.yaml` 文件，根据需要修改配置（见[配置说明](#配置说明)）

### 启动服务

#### 标准模式

```bash
python app.py
```

服务将在 `http://0.0.0.0:8080` 启动

#### 增量更新模式

```bash
python app_incremental.py
```

服务将在配置的端口启动，并自动创建 `scraped_data.db` 数据库

### 访问 API 文档

启动后访问：
- Swagger UI: `http://localhost:8080/docs`
- ReDoc: `http://localhost:8080/redoc`

---

## 使用指南

### 标准模式使用流程

#### 1. 上传 HTML 文件

```bash
curl -X POST "http://localhost:8080/upload" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@companies.html"
```

**响应示例：**
```json
{
  "job_id": "a1b2c3d4e5f6...",
  "filename": "companies.html",
  "file_type": "companies_list",
  "status": "processing",
  "message": "File uploaded successfully. Processing as companies_list"
}
```

#### 2. 查询处理状态

```bash
curl "http://localhost:8080/status/{job_id}"
```

**响应示例：**
```json
{
  "job_id": "a1b2c3d4e5f6...",
  "status": "completed",
  "progress": 100,
  "message": "Completed",
  "created_at": "2024-01-01T12:00:00",
  "completed_at": "2024-01-01T12:00:15"
}
```

#### 3. 获取处理结果

```bash
curl "http://localhost:8080/result/{job_id}"
```

**响应示例（公司列表）：**
```json
{
  "job_id": "a1b2c3d4e5f6...",
  "status": "completed",
  "file_type": "companies_list",
  "results": {
    "total_companies": 150,
    "columns": ["Company name", "Company domain name", "Industry", ...],
    "sample": [
      {
        "Company name": "Acme Corp",
        "Company domain name": "acme.com",
        "Industry": "Technology"
      }
    ]
  },
  "output_files": ["companies.csv", "companies.xlsx"],
  "error": null
}
```

#### 4. 下载文件

```bash
curl "http://localhost:8080/download/{job_id}/companies.xlsx" \
  --output companies.xlsx
```

### 增量更新模式使用流程

#### 1. 上传 HTML（浏览器扩展）

```bash
curl -X POST "http://localhost:8080/upload/extension" \
  -F "file=@companies.html" \
  -F "page_type=auto" \
  -F "incremental=true"
```

**响应示例：**
```json
{
  "success": true,
  "message": "成功处理公司列表",
  "stats": {
    "new_records": 45,
    "updated_records": 105,
    "skipped_records": 0,
    "total_records": 150
  },
  "data": {
    "type": "companies",
    "identifiers": {}
  }
}
```

#### 2. 查询数据

**获取公司列表：**
```bash
curl "http://localhost:8080/data/companies?skip=0&limit=100"
```

**获取联系人列表：**
```bash
curl "http://localhost:8080/data/contacts?skip=0&limit=100"
```

#### 3. 查看统计信息

```bash
curl "http://localhost:8080/stats"
```

**响应示例：**
```json
{
  "companies": 1250,
  "contacts": 3456,
  "deals": 234,
  "last_update": "2024-01-01T12:00:00"
}
```

---

## API 文档

### 标准模式 API (app.py)

#### POST /upload
上传 HTML 文件进行处理

**请求：**
- Content-Type: `multipart/form-data`
- Body: `file` (HTML 文件)

**响应：** `UploadResponse`

**速率限制：** 100次/小时

---

#### GET /status/{job_id}
查询任务处理状态

**参数：**
- `job_id` (path) - 任务ID

**响应：** `JobStatus`

---

#### GET /result/{job_id}
获取处理结果

**参数：**
- `job_id` (path) - 任务ID

**响应：** `ProcessingResult`

---

#### GET /download/{job_id}/{filename}
下载处理后的文件

**参数：**
- `job_id` (path) - 任务ID
- `filename` (path) - 文件名（如 `companies.xlsx`）

**响应：** 文件下载

---

#### GET /jobs
列出所有任务

**响应：**
```json
{
  "total": 10,
  "jobs": [...]
}
```

---

### 增量更新模式 API (app_incremental.py)

#### POST /upload/extension
浏览器扩展专用上传端点

**请求：**
- `file` - HTML 文件
- `page_type` - 页面类型（auto/companies/contacts/company_detail）
- `incremental` - 是否增量更新（true/false）

**响应：** `IncrementalResult`

---

#### GET /data/companies
获取公司数据

**参数：**
- `skip` (query) - 跳过记录数，默认 0
- `limit` (query) - 返回记录数，默认 100

---

#### GET /data/contacts
获取联系人数据

**参数：**
- `skip` (query) - 跳过记录数
- `limit` (query) - 返回记录数

---

#### GET /stats
获取统计信息

**响应：**
```json
{
  "companies": 1250,
  "contacts": 3456,
  "deals": 234,
  "last_update": "2024-01-01T12:00:00"
}
```

---

## 配置说明

### config.yaml 配置文件

```yaml
server:
  host: "0.0.0.0"      # 监听地址
  port: 8080           # 服务端口
  debug: false         # 调试模式
  workers: 4           # 工作进程数（生产环境）

upload:
  max_file_size: "50MB"           # 最大上传文件大小
  allowed_extensions:              # 允许的文件类型
    - ".html"
    - ".htm"
  upload_folder: "uploads"         # 上传文件存储目录
  output_folder: "output"          # 处理结果输出目录

security:
  enable_cors: true                # 启用CORS
  cors_origins:                    # 允许的跨域来源
    - "*"                          # 生产环境应配置具体域名
  rate_limit: "100/hour"           # API速率限制

logging:
  level: "INFO"                    # 日志级别
  file: "logs/web_scraper.log"    # 日志文件路径
  max_size: "10MB"                 # 日志文件最大大小
  backup_count: 5                  # 保留日志文件数量
```

### 配置建议

**开发环境：**
```yaml
server:
  debug: true
  workers: 1
security:
  cors_origins: ["*"]
logging:
  level: "DEBUG"
```

**生产环境：**
```yaml
server:
  debug: false
  workers: 4
security:
  cors_origins: ["https://yourdomain.com"]
  rate_limit: "100/hour"
logging:
  level: "INFO"
```

---

## 项目结构

```
web_scraper_system/
├── app.py                      # 标准模式主应用
├── app_incremental.py          # 增量更新模式主应用
├── scrapers.py                 # 爬虫模块
├── config.yaml                 # 配置文件
├── requirements.txt            # Python 依赖
├── README.md                   # 项目文档
│
├── uploads/                    # 上传文件目录
├── output/                     # 输出文件目录
│   └── {job_id}/              # 按任务ID组织的输出
│       ├── companies.csv
│       ├── companies.xlsx
│       └── ...
│
├── logs/                       # 日志目录
│   ├── web_scraper.log
│   └── incremental.log
│
├── static/                     # 静态文件（前端）
│
└── scraped_data.db            # SQLite 数据库（增量模式）
```

---

## 开发指南

### 爬虫模块 (scrapers.py)

系统包含三个爬虫类：

#### 1. CompanyScraper
提取公司列表数据

```python
from scrapers import CompanyScraper

scraper = CompanyScraper('companies.html')
df = scraper.scrape()

# df 是 pandas DataFrame，包含公司数据
# 自动清理 '--' 等无效数据
```

**识别特征：**
- 包含 `All companies` 文本
- 包含 `<table>` 标签

**输出列：**
- Company name
- Company domain name
- Industry
- Company owner
- City
- Postal code
- 其他动态列

---

#### 2. ContactScraper
提取联系人列表数据

```python
from scrapers import ContactScraper

scraper = ContactScraper('contacts.html')
df = scraper.scrape()
```

**识别特征：**
- 包含 `All contacts` 文本
- 包含 `<table>` 标签

**输出列：**
- Name
- Email
- Phone Number
- Primary company
- Title
- 其他动态列

---

#### 3. CompanyDetailScraper
提取公司详情页数据（返回3个表）

```python
from scrapers import CompanyDetailScraper

scraper = CompanyDetailScraper('company_detail.html')
company_df, contacts_df, deals_df = scraper.scrape()

# company_df: 公司基本信息
# contacts_df: 关联联系人列表
# deals_df: 交易记录列表
```

**识别特征：**
- 包含 `About this company` 文本

**输出：**

1. **公司信息表** (company_df)
   - Company Name
   - Company domain name
   - Industry
   - Company owner
   - City, Postal code
   - Time zone
   - LinkedIn company page
   - Description

2. **联系人表** (contacts_df)
   - Name
   - Title
   - Email
   - Phone

3. **交易表** (deals_df)
   - Deal Name
   - Amount
   - Stage
   - Close Date

---

### 扩展开发

#### 添加新的文件类型检测

在 `app.py` 中的 `detect_file_type()` 函数添加逻辑：

```python
def detect_file_type(file_path: Path) -> str:
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read(10000)

    # 添加新的检测逻辑
    if 'Your Custom Pattern' in content:
        return 'custom_type'

    # 现有逻辑...
```

#### 添加新的爬虫类

在 `scrapers.py` 中创建新类：

```python
class CustomScraper:
    def __init__(self, file_path):
        self.file_path = Path(file_path)

    def scrape(self):
        # 实现爬取逻辑
        with open(self.file_path, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f.read(), 'lxml')

        # 提取数据...
        data = []

        return pd.DataFrame(data)
```

在 `app.py` 中集成：

```python
from scrapers import CustomScraper

# 在 process_html_file() 函数中添加
elif file_type == 'custom_type':
    scraper = CustomScraper(str(file_path))
    df = scraper.scrape()
    # 保存逻辑...
```

---

### 数据库模型（增量模式）

#### CompanyRecord
```python
company_name (唯一主键)
domain
industry
owner
city
postal_code
data_json (完整数据JSON)
last_updated
source_url
```

#### ContactRecord
```python
email (唯一主键)
name
phone
company
title
data_json
last_updated
source_url
```

#### DealRecord
```python
deal_name (唯一主键)
company_name
amount
stage
close_date
data_json
last_updated
```

---

### 测试

#### 单元测试

```bash
# 安装测试依赖
pip install pytest pytest-asyncio httpx

# 运行测试
pytest
```

#### 手动测试

```bash
# 测试标准模式
curl -X POST "http://localhost:8080/upload" \
  -F "file=@test_data/companies.html"

# 测试增量模式
curl -X POST "http://localhost:8080/upload/extension" \
  -F "file=@test_data/companies.html" \
  -F "page_type=auto"
```

---

### 性能优化建议

1. **生产部署**
   - 使用多进程模式（workers: 4）
   - 配置 Nginx 反向代理
   - 启用 Gzip 压缩

2. **数据库优化**（增量模式）
   - 使用 PostgreSQL 替代 SQLite
   - 添加索引优化查询
   - 定期清理过期数据

3. **缓存策略**
   - 使用 Redis 替代内存存储 jobs_store
   - 缓存频繁查询的数据

4. **异步处理**
   - 使用 Celery + Redis 处理大批量任务
   - 实现任务队列和优先级

---

### 日志和监控

#### 日志位置

- 标准模式: `logs/web_scraper.log`
- 增量模式: `logs/incremental.log`

#### 日志级别

- **DEBUG**: 详细调试信息
- **INFO**: 一般信息（默认）
- **WARNING**: 警告信息
- **ERROR**: 错误信息

#### 日志轮转

- 单文件最大 10MB
- 保留最近 5 个日志文件

---

### 安全建议

1. **文件上传**
   - 限制文件大小（默认 50MB）
   - 只允许 .html/.htm 文件
   - 验证文件内容

2. **API 安全**
   - 启用速率限制（100次/小时）
   - 配置 CORS 白名单
   - 生产环境使用 HTTPS

3. **数据保护**
   - 定期备份数据库
   - 清理过期上传文件
   - 敏感数据加密存储

---

## 常见问题

### Q: 文件上传失败？
**A:** 检查文件大小是否超过 50MB，文件扩展名是否为 .html 或 .htm

### Q: 无法识别文件类型？
**A:** 确保 HTML 文件包含特定的识别标记：
- 公司列表: `All companies` + `<table>`
- 联系人列表: `All contacts` + `<table>`
- 公司详情: `About this company`

### Q: 增量模式数据没有更新？
**A:** 检查唯一键是否存在：
- 公司: `company_name`
- 联系人: `email`
- 交易: `deal_name`

### Q: 如何清空数据库？
**A:** 删除 `scraped_data.db` 文件，重启服务会自动创建新数据库

### Q: 如何在生产环境部署？
**A:** 推荐使用以下配置：
```bash
# 使用 systemd 或 supervisor 管理进程
# 配置 Nginx 反向代理
# 设置防火墙规则
# 使用 PostgreSQL 数据库
```

---

## 贡献指南

欢迎贡献代码和提出建议！

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

---

## 许可证

本项目采用 MIT 许可证

---

## 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 Issue
- 发送邮件

---

## 更新日志

### v2.0.0 (2024-01-01)
- 新增增量更新模式
- 添加 SQLite 数据库支持
- 实现数据去重和更新逻辑
- 支持浏览器扩展集成

### v1.0.0 (2024-01-01)
- 初始版本发布
- 支持三种 HTML 类型提取
- FastAPI 后端实现
- 异步任务处理
- API 文档生成
