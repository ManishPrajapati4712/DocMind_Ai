# DocMind AI Pro

<div align="center">

**Multi-User SaaS AI Workspace — Chat with your documents locally.**

![Stack](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)
![Stack](https://img.shields.io/badge/React-19-61DAFB?logo=react)
![Stack](https://img.shields.io/badge/LangChain-0.3-1C3C3C?logo=langchain)
![Stack](https://img.shields.io/badge/Ollama-qwen3:8b-000000)
![Stack](https://img.shields.io/badge/PostgreSQL-15-336791?logo=postgresql)
![Stack](https://img.shields.io/badge/FAISS-1.9-blue)

</div>

---

## Overview

DocMind AI Pro is a production-quality, locally-hosted AI document workspace. Upload PDFs, DOCX, and TXT files — then chat with them using **qwen3:8b** via Ollama. Every answer cites the exact source paragraph. Your data never leaves your machine.

### Key Features

| Feature | Implementation |
|---|---|
| 🔐 Authentication | JWT (access + refresh tokens), bcrypt passwords |
| 📄 Document upload | PDF, DOCX, TXT — drag & drop, multi-file |
| 🤖 RAG pipeline | LangChain → FAISS → qwen3:8b (local) |
| 📡 Streaming chat | Server-Sent Events (real-time token streaming) |
| 📚 Source citations | File, paragraph, page, excerpt, relevance score |
| 🎤 Voice | Browser Web Speech API (STT + TTS) |
| 🌐 Multi-language | English, Hindi, Gujarati (AI responds in selected language) |
| 📊 Analytics | Live charts — uploads, activity, storage, languages |
| 🎨 Dark/Light mode | Persisted, system-aware |
| 🐳 Docker | Compose: PostgreSQL + FastAPI + Frontend |

---

## Tech Stack

**Frontend**
- React 19, TanStack Router/Start, TanStack Query
- Tailwind CSS v4, Framer Motion, Recharts
- TypeScript

**Backend**
- Python 3.12, FastAPI 0.115, Uvicorn
- SQLAlchemy 2.0 (async), asyncpg, PostgreSQL 15
- LangChain 0.3, LangChain-Ollama
- FAISS (per-user vector index)
- python-jose (JWT), passlib/bcrypt

**AI**
- Ollama (local inference server)
- Model: `qwen3:8b` (chat)
- Embeddings: `nomic-embed-text`
- PyPDF, python-docx for text extraction

---

## Prerequisites

| Tool | Version | Install |
|---|---|---|
| Node.js | 20+ | https://nodejs.org |
| Bun | latest | `npm install -g bun` |
| Python | 3.12+ | https://python.org |
| PostgreSQL | 15+ | https://postgresql.org |
| Ollama | latest | https://ollama.ai |

---

## Quick Start (Local Development)

### 1. Clone and configure

```bash
git clone <your-repo-url>
cd "DocMind AI Pro"
cp .env.example .env
# Edit .env if needed (defaults work for local dev)
```

### 2. PostgreSQL setup

```bash
# Connect to PostgreSQL
psql -U postgres

# Create database
CREATE DATABASE docmind;
\q

# The schema is auto-created by FastAPI on startup via SQLAlchemy
# Or manually: psql -U postgres -d docmind -f database/schema.sql
```

### 3. Ollama setup

```bash
# Install Ollama from https://ollama.ai
# Then pull the required models:

ollama pull qwen3:8b
ollama pull nomic-embed-text

# Start Ollama server (runs automatically on most installs)
ollama serve
```

### 4. Backend setup

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Start FastAPI server
python -m uvicorn backend.main:app --reload --port 8000
```

The backend will:
- Auto-create all database tables
- Check Ollama availability and log setup instructions
- Start serving at http://localhost:8000

API docs: http://localhost:8000/api/docs

### 5. Frontend setup

```bash
# In a new terminal (from project root)
bun install

# Start dev server
bun run dev
```

Frontend runs at: http://localhost:3000

---

## Docker Setup

### Prerequisites

- Docker + Docker Compose v2
- Ollama running on host machine with models pulled

```bash
# Pull Ollama models first (on your host)
ollama pull qwen3:8b
ollama pull nomic-embed-text

# Copy environment file
cp .env.example .env

# Build and start all services
docker compose up --build

# Run in background
docker compose up -d

# View logs
docker compose logs -f backend
```

**Services:**
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/api/docs
- PostgreSQL: localhost:5432

### Stop Docker

```bash
docker compose down          # Stop services
docker compose down -v       # Stop + remove volumes (deletes all data)
```

---

## Project Structure

```
DocMind AI Pro/
├── src/                          # React frontend
│   ├── routes/                   # Pages (TanStack Router)
│   │   ├── index.tsx             # Landing page
│   │   ├── login.tsx             # Login
│   │   ├── register.tsx          # Register
│   │   ├── dashboard.tsx         # Dashboard
│   │   ├── chat.tsx              # AI Chat (streaming)
│   │   ├── upload.tsx            # Document management
│   │   ├── analytics.tsx         # Analytics charts
│   │   ├── profile.tsx           # User profile
│   │   └── settings.tsx          # Settings
│   ├── components/
│   │   ├── layout/               # AppShell, Sidebar, Topbar
│   │   └── ui/                   # shadcn/ui components
│   ├── lib/
│   │   ├── api/index.ts          # API layer (all backend calls)
│   │   └── auth-store.ts         # JWT token management
│   └── providers/
│       ├── theme-provider.tsx    # Dark/light mode
│       └── language-provider.tsx # Multi-language
│
├── backend/                      # Python FastAPI backend
│   ├── main.py                   # FastAPI app entry point
│   ├── config/settings.py        # Pydantic settings
│   ├── models/                   # SQLAlchemy ORM models
│   ├── auth/                     # JWT, bcrypt, dependencies
│   ├── routes/                   # API routers
│   │   ├── auth.py               # Register/login/refresh
│   │   ├── documents.py          # Upload/list/delete/preview
│   │   ├── chat.py               # Sessions + streaming ask
│   │   ├── analytics.py          # Stats + trends
│   │   ├── profile.py            # Avatar/edit/password
│   │   └── settings.py           # Preferences + notifications
│   ├── rag/                      # RAG pipeline
│   │   ├── chunker.py            # Text splitter
│   │   ├── embedder.py           # Ollama embeddings
│   │   ├── vector_store.py       # Per-user FAISS index
│   │   ├── llm.py                # Ollama LLM wrapper
│   │   └── qa_chain.py           # Full RAG chain + SSE streaming
│   ├── services/                 # Business logic
│   ├── utils/                    # Text extraction, file validation
│   ├── uploads/                  # Stored documents (gitignored)
│   └── faiss_indexes/            # Per-user vector indexes (gitignored)
│
├── database/schema.sql           # PostgreSQL schema reference
├── .env.example                  # Environment template
├── docker-compose.yml            # Docker orchestration
└── Dockerfile                    # Multi-stage build
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Login → JWT tokens |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Get current user |
| POST | `/api/v1/documents/upload` | Upload files (multipart) |
| GET | `/api/v1/documents` | List documents |
| DELETE | `/api/v1/documents/{id}` | Delete document |
| GET | `/api/v1/chat/sessions` | List chat sessions |
| POST | `/api/v1/chat/sessions/{id}/ask` | Streaming RAG answer (SSE) |
| GET | `/api/v1/analytics/dashboard` | Dashboard stats |
| PATCH | `/api/v1/profile` | Update profile |
| PATCH | `/api/v1/settings` | Update settings |

Full interactive docs: http://localhost:8000/api/docs

---

## RAG Flow

```
User Question
     │
     ▼
Embed with nomic-embed-text (Ollama)
     │
     ▼
FAISS similarity search (per-user index)
Top-5 relevant chunks retrieved
     │
     ▼
Build context prompt with source metadata
     │
     ▼
qwen3:8b (Ollama) — streaming generation
     │
     ▼
SSE stream tokens to frontend
     │
     ▼
Source citations displayed (file, paragraph, excerpt, score)
```

**Answer rule:** The model only answers from document context. If the answer isn't in the documents, it returns: *"This information was not found in the uploaded documents."*

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async PostgreSQL URL |
| `SECRET_KEY` | *(required)* | JWT signing secret |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `qwen3:8b` | Chat model |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model |
| `MAX_UPLOAD_SIZE_MB` | `20` | Max file size |
| `CHUNK_SIZE` | `512` | RAG chunk size (tokens) |
| `RETRIEVER_TOP_K` | `5` | Top-K chunks for retrieval |

---

## Troubleshooting

**Backend won't start:**
```bash
# Check PostgreSQL is running
pg_isready -U postgres -d docmind

# Check Python path
python -c "import backend"
```

**Ollama not responding:**
```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve

# Pull models
ollama pull qwen3:8b
ollama pull nomic-embed-text
```

**FAISS import error:**
```bash
pip install faiss-cpu==1.9.0
```

**Frontend auth issues:**
- Clear localStorage in browser DevTools → Application → Local Storage
- Check that backend CORS includes your frontend URL

---

## License

MIT — build on it, ship it, make it yours.

---

*Built with ❤️ using FastAPI, LangChain, Ollama, and React.*
