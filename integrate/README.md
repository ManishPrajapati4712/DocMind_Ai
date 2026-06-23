# DocMind AI Pro — Future Integrations

This folder reserves space for the Phase 2 AI stack. Nothing here is wired up
during Phase 1 — these are placeholders the next developer (Antigravity) can
fill in.

## Planned Stack

| Layer            | Technology         | Purpose                                       |
| ---------------- | ------------------ | --------------------------------------------- |
| API              | FastAPI            | REST/streaming endpoints, auth, file ops      |
| Orchestration    | LangChain          | RAG pipelines, tool calling, agents           |
| LLM              | Ollama + qwen3:8b  | Local-first model serving                     |
| Vector store     | FAISS              | Document embeddings + similarity search       |
| Database         | PostgreSQL         | Users, chats, analytics, settings             |
| Container        | Docker             | Reproducible local + prod deploys             |

## Suggested Module Layout

```
integrate/
├── fastapi/           # FastAPI app, routers, dependencies
│   ├── main.py
│   ├── routers/       # auth, documents, chat, analytics
│   └── deps.py
├── langchain/         # Chains, retrievers, prompts
│   ├── chains/
│   ├── retrievers/
│   └── prompts/
├── ollama/            # Ollama client wrapper + model config
├── faiss/             # Index build / persistence helpers
├── db/                # SQLAlchemy models, Alembic migrations
└── docker/            # Dockerfile, docker-compose.yml
```

## Frontend Contract

The frontend already calls a stable API surface defined in
`src/lib/api/index.ts`. Implement matching FastAPI routes — no UI changes
should be required.
