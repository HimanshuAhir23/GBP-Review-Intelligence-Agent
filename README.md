# GBP Review Intelligence Agent

An enterprise-grade, AI-powered Google Business Profile (GBP) customer review intelligence platform built with **Django REST Framework**, **MySQL 8.x**, **Celery + Redis**, **Google Gemini / OpenAI**, and **React + TypeScript + Tailwind CSS**.

---

## 1. Problem Statement & Overview

Businesses receiving hundreds of Google Business Profile reviews struggle to extract actionable insights from star ratings alone. A 5-star review may still hide a cleanliness or pricing complaint, and a single review often praises one aspect (e.g., *Staff Behaviour*) while criticizing another (e.g., *Waiting Time*).

**GBP Review Intelligence Agent** solves this by:
1. Ingesting GBP reviews via validated Excel uploads (`.xlsx` / `.xls`).
2. Running a **two-level AI analysis pipeline**:
   - **Level 1 (Review-Level)**: Overall sentiment (`Positive`, `Negative`, `Neutral`, `Mixed`), confidence estimate, customer experience summary, key topics, positive/negative aspects, customer intent, complaint category, and contextual AI analysis.
   - **Level 2 (Attribute-Level)**: Dynamically identifying only the explicitly or implicitly mentioned attributes for that business category (plus custom attributes), assigning each attribute an independent sentiment, confidence estimate, exact evidence quote, importance, and recommended improvement area.
3. Visualizing insights in an interactive SaaS analytics dashboard and exporting a formatted **two-sheet Excel report**.

---

## 2. Features

- **Excel Import & Validation**: Drag-and-drop upload, pre-import preview, mandatory column validation, row-level error reporting (blank text, invalid ratings, duplicate Review IDs), and raw source record preservation.
- **Background Processing**: Celery + Redis batch processing with progress tracking, duplicate-analysis prevention, and exponential-backoff retries for transient AI provider failures.
- **Configurable AI Layer**: Supports **Google Gemini** (`google-genai`), **OpenAI** (`openai`), and a clearly labeled **Demo/Mock Mode** (`AI_PROVIDER=mock`) for testing without paid API keys.
- **Dynamic Attribute Taxonomy**: Pre-seeded attributes and parent-child hierarchies for 5 industries (*Restaurant / Hotel*, *Hospital / Healthcare*, *Retail / Shopping*, *Banking / Financial Services*, *Automobile / Service Center*), plus UI & API support for custom categories and attributes.
- **Enterprise Analytics Dashboard**: KPI cards, sentiment & attribute distributions, time-series trends, drill-down review details, and filtered Excel exports.
- **Two-Sheet Excel Export**: Formatted OpenPyXL workbook (`Review Summary` + `Attribute-Level Sentiment`) with bold headers, frozen panes, auto-filters, wrapped text, and formula-injection sanitization.

---

## 3. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide React
- **Backend**: Python 3.13, Django 5.2, Django REST Framework, django-filter, django-cors-headers, Pandas, OpenPyXL, xlrd, Pydantic
- **Async Queue**: Celery 5, Redis
- **Database**: MySQL 8.x (via PyMySQL + Cryptography; optional SQLite toggle for isolated unit tests)
- **AI Providers**: Google Gemini (`google-genai`), OpenAI (`openai`), Local Heuristic Demo Mode (`mock`)

---

## 4. Folder Structure

```text
GBP Review Intelligence Agent/
├── .gitignore
├── README.md
├── sample_reviews.xlsx
├── backend/
│   ├── .env.example
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/                  # Django settings, URLs, Celery app
│   ├── common/                  # Pagination, permissions, exception handler
│   ├── apps/
│   │   ├── businesses/          # Business model & CRUD API
│   │   ├── attributes/          # AttributeDefinition, hierarchies & seed_attributes
│   │   ├── reviews/             # Review & ReviewAttribute models & read APIs
│   │   ├── imports/             # ImportBatch, Excel parser, Celery tasks
│   │   ├── intelligence/        # Analysis trigger, summary, attributes, trends APIs
│   │   └── exports/             # Two-sheet OpenPyXL workbook exporter
│   ├── services/
│   │   ├── ai/                  # Schemas, prompts, Gemini/OpenAI/Mock providers, pipeline
│   │   └── analytics/           # Dashboard & attribute aggregation queries
│   └── tests/                   # Automated unit & integration tests
└── frontend/
    ├── .env.example
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── components/          # Badges, ToastProvider, ConfirmDialog, EmptyState
        ├── layouts/             # Responsive SidebarLayout
        ├── pages/               # Dashboard, Reviews, ReviewDetails, Import, Attributes, Config, Exports
        ├── services/            # Typed Axios API client
        └── types/               # TypeScript interfaces
```

---

## 5. Prerequisites

- **Prerequisites**:
  - **Python** 3.11+ (tested on 3.13.7)
  - **Node.js** 18+ & **npm** (tested on Node v24.2.0 / npm 11.3.0)
  - **MySQL** (verified on MySQL Server `26.7.0`; compatible with MySQL 8.x)
  - **Redis** (e.g., Redis on Windows or Docker Redis)

---

## 6. Setup & Installation

### A. MySQL Database Setup
Create the database and user in MySQL 8.x:
```sql
CREATE DATABASE gbp_review_intelligence CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'gbp_user'@'localhost' IDENTIFIED BY 'your_strong_password';
GRANT ALL PRIVILEGES ON gbp_review_intelligence.* TO 'gbp_user'@'localhost';
FLUSH PRIVILEGES;
```

### B. Backend Environment & Virtual Environment
1. Copy `backend/.env.example` to `backend/.env` and fill in your MySQL credentials (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`) and `DJANGO_SECRET_KEY`.
2. Create and activate the virtual environment, then install dependencies:
   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Run database migrations and seed default category attributes:
   ```powershell
   python manage.py migrate
   python manage.py seed_attributes
   ```

### C. Frontend Environment & Installation
1. Copy `frontend/.env.example` to `frontend/.env` (default `VITE_API_BASE_URL=http://127.0.0.1:8000/api`).
2. Install packages:
   ```powershell
   cd frontend
   npm install
   ```

### D. Configuring AI Providers
In `backend/.env`:
- **Demo / Mock Mode** (no API key required; clearly labeled `[DEMO MODE]` in UI & DB):
  ```env
  AI_PROVIDER=mock
  ```
- **Google Gemini** (verified with `gemini-3.5-flash-lite`; free-tier quotas/rate limits apply and transient `503`/`429` spikes are retried automatically without falling back to mock mode):
  ```env
  AI_PROVIDER=gemini
  GEMINI_API_KEY=your_gemini_api_key
  GEMINI_MODEL=gemini-3.5-flash-lite
  ```
- **OpenAI**:
  ```env
  AI_PROVIDER=openai
  OPENAI_API_KEY=your_openai_api_key
  OPENAI_MODEL=gpt-4o-mini
  ```

---

## 7. Running the Application

Open four terminals (or run Redis as a Windows service):

1. **Redis Server**:
   ```powershell
   "C:\Program Files\Redis\redis-server.exe"
   ```
2. **Celery Worker** (from `backend/`):
   ```powershell
   .\venv\Scripts\celery.exe -A config worker -l info --pool=solo
   ```
3. **Django API Server** (from `backend/`):
   ```powershell
   .\venv\Scripts\python.exe manage.py runserver 8000
   ```
4. **React Frontend** (from `frontend/`):
   ```powershell
   npm run dev
   ```
Open `http://localhost:5173` in your browser and upload `sample_reviews.xlsx` on the **Excel Import** page.

---

## 8. Excel Input & Output Formats

### Input Format (`.xlsx` / `.xls`)
| Column | Required | Description |
|---|---|---|
| `Review ID` | Yes | Unique review reference (duplicates are skipped) |
| `Business Name` | Yes | Store or business name |
| `Brand Name` | No | Parent brand name |
| `Business Category` | Yes | Industry category |
| `Review Text` | Yes | Customer review content |
| `Star Rating` | Yes | Integer `1` to `5` |
| `Reviewer Name` | No | Customer name |
| `Review Date` | No | Date (`YYYY-MM-DD`) |

### Output Format (Two-Sheet `.xlsx`)
- **Sheet 1: `Review Summary`** (13 columns): `Review ID`, `Business Name`, `Business Category`, `Overall Sentiment`, `Overall Sentiment Score`, `Customer Experience`, `Key Topics`, `Positive Aspects`, `Negative Aspects`, `Customer Intent`, `Complaint Category`, `AI Analysis`, `Processing Date`.
- **Sheet 2: `Attribute-Level Sentiment`** (11 columns, one row per detected attribute): `Review ID`, `Attribute`, `Sentiment`, `Customer Feedback`, `Attribute ID`, `Parent Attribute`, `Attribute Category`, `Sentiment Confidence`, `Evidence / Review Text`, `Attribute Importance`, `Recommended Improvement Area`.

---

## 9. REST API Endpoints

- `GET /api/health/` — Health check
- `GET/POST /api/businesses/`, `GET/PUT/DELETE /api/businesses/{id}/` — Businesses
- `GET/POST /api/attributes/`, `PUT/DELETE /api/attributes/{id}/`, `GET /api/attributes/categories/`, `POST /api/attributes/seed/` — Attribute configuration
- `POST /api/imports/preview/` — Validate & preview Excel without saving
- `POST /api/reviews/import/` (or `POST /api/imports/upload/`) — Upload Excel & enqueue batch
- `GET /api/imports/`, `GET /api/imports/{id}/status/` — Batch progress & row errors
- `GET /api/reviews/`, `GET /api/reviews/{id}/` — Paginated reviews & detail view
- `POST /api/intelligence/analyze/` — Trigger analysis (`review_ids`, `batch_id`, `business_id`, `sync`)
- `GET /api/intelligence/summary/`, `GET /api/intelligence/attributes/`, `GET /api/intelligence/trends/` — Analytics endpoints
- `GET /api/exports/full/`, `GET /api/exports/reviews/`, `GET /api/exports/attributes/` — Excel downloads

---

## 10. Testing

### Backend Automated Tests
Run all unit and integration tests (uses isolated in-memory SQLite when `USE_SQLITE_FOR_TESTS=True`):
```powershell
$env:USE_SQLITE_FOR_TESTS="True"
backend\venv\Scripts\python.exe backend\manage.py test tests -v 2
```

### Frontend Production Build
```powershell
cd frontend
npm run build
```

---

## 11. Production Handoff & Known Limitations

### Production Deployment Checklist
- Set `DJANGO_DEBUG=False` in `backend/.env`.
- Restrict `DJANGO_ALLOWED_HOSTS` to your production domain(s) (never `*`).
- Configure `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` to your production frontend origin(s).
- Set `SESSION_COOKIE_SECURE=True` and `CSRF_COOKIE_SECURE=True` behind HTTPS.
- Set a strong `API_ACCESS_KEY` in `backend/.env` if exposing APIs over a network.

### Known Limitations
- Actual Google Business Profile OAuth/API extraction is intentionally out of scope; data ingestion is via Excel uploads.
- `AI_PROVIDER=mock` uses deterministic keyword/clause heuristics for zero-cost demo testing and should not be treated as live LLM semantic understanding.
- On Windows, Celery requires `--pool=solo` (or `threads`) and `CELERY_WORKER_ENABLE_REMOTE_CONTROL=False` for compatibility with older Windows Redis 3.x builds.

### Troubleshooting
- **Vite `FATAL ERROR: Zone Allocation failed` on Windows**: `frontend/package.json` caps Node V8 old-space (`--max-old-space-size=1024` for `dev`, `1536` for `build`) to prevent memory exhaustion on 8 GB hosts.
- **Celery `ResponseError: Write commands not allowed after non deterministic commands`**: Ensure `CELERY_WORKER_ENABLE_REMOTE_CONTROL=False` (default in `settings.py`) and start Celery with `--pool=solo --without-mingle --without-gossip --without-heartbeat`.
- **Gemini `503 UNAVAILABLE` or `429` errors**: Free-tier endpoints may experience temporary demand spikes or rate limits. Celery automatically retries transient failures (`AI_MAX_RETRIES`) without silently falling back to mock mode.
