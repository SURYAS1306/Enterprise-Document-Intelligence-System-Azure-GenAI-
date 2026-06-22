# Enterprise Document Intelligence System

Production-ready enterprise document intelligence platform built on Azure GenAI services. Automatically processes large volumes of documents (PDFs, financial reports, invoices, contracts, audit reports), extracts structured information, generates embeddings, and provides intelligent question-answering through a Retrieval-Augmented Generation (RAG) pipeline.

**Target throughput:** 50,000+ documents daily

## Architecture

```
Document Upload → Azure Blob Storage → Processing Pipeline
    → Text Extraction → Chunking → Embedding Generation
    → Azure AI Search + Cosmos DB → RAG Engine → Azure OpenAI → Response
```

### Components

| Component | Technology |
|-----------|-----------|
| API | FastAPI + Uvicorn |
| LLM / Embeddings | Azure OpenAI (GPT-4o, text-embedding-3-large) |
| Search | Azure AI Search (vector + semantic + hybrid) |
| Document OCR | Azure Document Intelligence |
| Metadata Store | Azure Cosmos DB |
| File Storage | Azure Blob Storage |
| Async Processing | Azure Service Bus + Worker Pool |
| Secrets | Azure Key Vault |
| Monitoring | Azure Monitor / Application Insights |
| Orchestration | LangChain |
| IaC | Bicep + Terraform |
| CI/CD | GitHub Actions |

## Project Structure

```
enterprise-document-intelligence/
├── app/
│   ├── api/v1/           # REST API routes
│   ├── core/             # Config, dependencies, exceptions
│   ├── models/           # Domain models & Pydantic schemas
│   ├── services/
│   │   ├── azure/        # Azure service integrations
│   │   ├── ingestion/    # Document upload & validation
│   │   ├── processing/   # Chunking, embedding, pipeline
│   │   ├── rag/            # RAG engine
│   │   ├── extraction/     # Information extraction
│   │   ├── summarization/  # Document summarization
│   │   ├── security/       # JWT auth & RBAC
│   │   └── monitoring/     # Telemetry
│   ├── workers/          # Service Bus worker
│   └── main.py           # FastAPI application
├── azure_functions/      # Azure Functions trigger
├── infra/                # Bicep & Terraform templates
├── tests/                # 40+ unit & integration tests
├── .github/workflows/    # CI/CD pipeline
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Quick Start

### Prerequisites

- Python 3.12+
- Docker & Docker Compose
- Azure subscription (for production deployment)

### Local Development

```bash
# Clone and setup
cd enterprise-document-intelligence
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your Azure credentials

# Run with Docker Compose (includes Cosmos DB emulator, Redis, Azurite)
docker-compose up -d

# Or run directly
uvicorn app.main:app --reload --port 8000
```

### API Documentation

Once running, access:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **Health Check:** http://localhost:8000/api/v1/health

## API Endpoints

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/token` | Obtain JWT token |

**Demo credentials:**

| Role | Username | Password |
|------|----------|----------|
| Admin | admin | admin123 |
| Analyst | analyst | analyst123 |
| Viewer | viewer | viewer123 |

### Documents

| Method | Endpoint | Description | Role |
|--------|----------|-------------|------|
| POST | `/api/v1/documents/upload` | Upload single document | Admin |
| POST | `/api/v1/documents/bulk-upload` | Bulk upload | Admin |
| GET | `/api/v1/documents` | List documents | All |
| GET | `/api/v1/documents/{id}` | Get document | All |
| POST | `/api/v1/documents/process` | Process document | Admin |
| POST | `/api/v1/documents/extract` | Extract structured data | Analyst |
| DELETE | `/api/v1/documents/{id}` | Delete document | Admin |

### Chat & RAG

| Method | Endpoint | Description | Role |
|--------|----------|-------------|------|
| POST | `/api/v1/chat/query` | Ask questions (RAG) | Analyst |
| POST | `/api/v1/chat/summarize` | Generate summary | Analyst |

### Search

| Method | Endpoint | Description | Role |
|--------|----------|-------------|------|
| GET/POST | `/api/v1/search` | Semantic/vector/hybrid search | Analyst |

## Usage Examples

### Upload and Query

```bash
# Get token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' | jq -r .access_token)

# Upload document
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@financial_report.pdf" \
  -F "document_type=financial_report" \
  -F "company_name=Acme Corp" \
  -F "year=2024"

# Process document
curl -X POST http://localhost:8000/api/v1/documents/process \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "<document-id>"}'

# Ask a question
curl -X POST http://localhost:8000/api/v1/chat/query \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "What was the company revenue in 2024?"}'
```

## Core Features

### Document Processing Pipeline
- Azure Document Intelligence for OCR, table extraction, layout analysis
- Local fallback extractors for PDF, DOCX, TXT, CSV, Excel
- Configurable chunking: recursive, semantic, sliding window
- Batch embedding generation via Azure OpenAI

### RAG Engine
- Hybrid search (vector + keyword + semantic ranking)
- Citation support with source attribution
- Confidence scoring and hallucination reduction
- Multi-turn conversational context with session memory

### Information Extraction
- Financial KPIs: revenue, profit, EBITDA, assets, liabilities
- Contract intelligence: parties, dates, values, clauses
- Compliance data: violations, risk indicators, regulatory references
- Regex + LLM hybrid extraction

### Security
- JWT authentication with role-based access control (RBAC)
- Roles: Admin, Analyst, Viewer
- API rate limiting
- Azure Key Vault integration for secrets
- Encryption at rest and in transit

### Scalability
- Azure Service Bus queue-based async processing
- Horizontal worker scaling via Container Apps
- Dead letter queue for failed messages
- Retry logic with exponential backoff

## Testing

```bash
# Run all tests (40+ test cases)
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=app --cov-report=term-missing
```

## Deployment

### Azure (Bicep)

```bash
az group create --name edi-prod-rg --location eastus
az deployment group create \
  --resource-group edi-prod-rg \
  --template-file infra/bicep/main.bicep \
  --parameters environmentName=prod
```

### Azure (Terraform)

```bash
cd infra/terraform
terraform init
terraform plan -var="environment=prod"
terraform apply
```

### Docker Production

```bash
docker build -t edi-api:latest .
docker run -p 8000:8000 --env-file .env edi-api:latest
```

### CI/CD

GitHub Actions pipeline (`.github/workflows/ci-cd.yml`):
1. Lint (Ruff)
2. Test (Pytest + coverage)
3. Docker build & push
4. Deploy to Azure App Service + Functions

Required secrets: `AZURE_CREDENTIALS`, `AZURE_WEBAPP_NAME`, `AZURE_FUNCTION_APP_NAME`

## Environment Variables

See [`.env.example`](.env.example) for the full list. Key variables:

| Variable | Description |
|----------|-------------|
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI resource endpoint |
| `AZURE_OPENAI_API_KEY` | API key |
| `AZURE_SEARCH_ENDPOINT` | AI Search endpoint |
| `COSMOS_ENDPOINT` | Cosmos DB endpoint |
| `AZURE_STORAGE_CONNECTION_STRING` | Blob storage connection |
| `SERVICE_BUS_CONNECTION_STRING` | Service Bus for async processing |
| `SECRET_KEY` | JWT signing key |

## License

MIT
