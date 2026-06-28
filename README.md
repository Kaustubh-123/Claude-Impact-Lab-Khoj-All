# Claude Impact Lab — Kumbh Mela 2027 · Team 21

> **A Khoj-based personal AI research assistant** designed to serve pilgrims, volunteers, and administrators at Kumbh Mela 2027 — helping them navigate information, retrieve documents, and get real-time answers at scale.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Backend Architecture](#3-backend-architecture)
4. [Frontend Architecture](#4-frontend-architecture)
5. [Chat Request & Streaming Flow](#5-chat-request--streaming-flow)
6. [Content Ingestion Pipeline](#6-content-ingestion-pipeline)
7. [Deep Research Loop](#7-deep-research-loop)
8. [Database Schema](#8-database-schema)
9. [API Surface](#9-api-surface)
10. [Deployment Stack](#10-deployment-stack)
11. [Environment Variables](#11-environment-variables)
12. [Getting Started](#12-getting-started)

---

## 1. System Overview

The application is a **full-stack AI assistant** with a Python backend (FastAPI + Django hybrid) and a Next.js 15 frontend. It is model-agnostic — capable of routing to OpenAI, Anthropic, Google Gemini, or any OpenAI-compatible local endpoint (Ollama, vLLM). Core capabilities:

| Capability | Implementation |
|---|---|
| Semantic document search | Bi-encoder (sentence-transformers) + cross-encoder reranking over pgvector |
| Streaming AI chat | Server-Sent Events (SSE) via FastAPI `StreamingResponse` |
| Deep Research mode | Multi-iteration agentic loop (tool-picker → executor → synthesizer) |
| Web search | SearXNG (self-hosted) · Serper · Exa · Firecrawl |
| Code execution | Sandboxed Python via Terrarium (self-hosted) or E2B |
| Computer operator | Browser + desktop automation via Playwright / Anthropic computer-use |
| Automations | Cron-scheduled tasks via APScheduler + Django job store |
| Custom agents | Personas with scoped tools, output modes, and privacy levels |
| Memory | Long-term user memory with vector-similarity retrieval |
| Interfaces | Web · Desktop (Electron) · Android (TWA) · Obsidian · Emacs |

---

## 2. High-Level Architecture

```mermaid
flowchart TD
    subgraph Clients["Client Interfaces"]
        WEB["🌐 Web App\n(Next.js 15)"]
        DESK["🖥️ Desktop\n(Electron)"]
        MOB["📱 Android\n(TWA / Capacitor)"]
        OBS["🔌 Obsidian Plugin"]
        EMACS["🐃 Emacs Package"]
    end

    subgraph Backend["Backend — FastAPI + Django (Uvicorn / Gunicorn)"]
        direction TB
        API["FastAPI Routers\n/api/*"]
        DJANGO["/server — Django\nAdmin · Auth · ORM"]
        PROC["Processor Layer\nConversation · Tools · Embeddings"]
        SCHED["APScheduler\nAutomations / Cron"]
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL 15\n+ pgvector")]
        MODELS["Sentence-Transformers\nBI-ENCODER + CROSS-ENCODER"]
    end

    subgraph ExternalTools["External Services"]
        LLM["LLM Providers\nOpenAI · Anthropic · Google\nOllama / vLLM (local)"]
        SEARCH["Web Search\nSearXNG · Serper · Exa · Firecrawl"]
        SANDBOX["Code Sandbox\nTerrarium · E2B"]
        COMPUTER["Computer Operator\nBrowser · Desktop"]
        NOTIONGH["Knowledge Sources\nNotion · GitHub"]
    end

    Clients -->|HTTPS / SSE / WebSocket| API
    API --> PROC
    API --> DJANGO
    PROC --> PG
    PROC --> MODELS
    PROC --> LLM
    PROC --> SEARCH
    PROC --> SANDBOX
    PROC --> COMPUTER
    PROC --> NOTIONGH
    DJANGO --> PG
    SCHED --> API
```

---

## 3. Backend Architecture

### 3.1 Server Initialisation

```mermaid
flowchart TD
    START(["python main.py"])
    DJANGO_SETUP["django.setup()\nRun migrations\nCollect static files"]
    FASTAPI["FastAPI app created\nCORS middleware added"]
    ROUTES["configure_routes(app)\nMount all routers"]
    DJANGO_MOUNT["app.mount /server → Django ASGI\napp.mount /static → StaticFiles"]
    SCHED["BackgroundScheduler started\nLeader election via ProcessLock"]
    UVICORN["uvicorn.run()\nport 42110"]

    START --> DJANGO_SETUP --> FASTAPI --> ROUTES --> DJANGO_MOUNT --> SCHED --> UVICORN
```

### 3.2 Router Map

```mermaid
flowchart LR
    APP["FastAPI App"]

    APP --> R1["/api\nSearch · Transcribe\nSettings · User"]
    APP --> R2["/api/chat\nConversations · Stream\nSSE Chat Endpoint"]
    APP --> R3["/api/agents\nAgent CRUD"]
    APP --> R4["/api/automation\nScheduled Tasks"]
    APP --> R5["/api/model\nModel Config"]
    APP --> R6["/api/memories\nUser Memories"]
    APP --> R7["/api/content\nDocument Ingestion"]
    APP --> R8["/api/notion\nNotion Sync"]
    APP --> R9["/auth\nGoogle OAuth · Magic Link"]
    APP --> R10["/api/subscription\nBilling (optional)"]
    APP --> R11["/api/phone\nTwilio SMS (optional)"]
    APP --> DJANGO["/server\nDjango Admin + Auth"]
    APP --> STATIC["/static\nBuilt Next.js assets"]
```

### 3.3 Processor Layer

```mermaid
flowchart TD
    subgraph Conversation["processor/conversation/"]
        PROMPTS["prompts.py\nSystem prompts · Few-shot templates"]
        UTILS["utils.py\nChatML builder · History truncation\nSSE event types · Tracer"]
        OPENAI_UTILS["openai/utils.py\nToken counting · Retry logic"]
    end

    subgraph ContentProc["processor/content/"]
        PDF_P["pdf/ — PyMuPDF"]
        MD_P["markdown/ — mistletoe"]
        DOCX_P["docx/ — python-docx"]
        ORG_P["org_mode/ — orgnode"]
        IMG_P["images/ — vision LLM"]
        NOTION_P["notion/ — Notion API"]
        GH_P["github/ — GitPython"]
        TTE["text_to_entries.py\nChunking + metadata"]
    end

    subgraph Tools["processor/tools/"]
        ONLINE["online_search.py\nSearXNG · Serper · Exa · Firecrawl\nWebpage scraping"]
        CODE["run_code.py\nPython codegen → Terrarium / E2B"]
        MCP_T["mcp.py\nMCP server client"]
        IMG_GEN["image/generate.py\nDALL-E · Replicate · Google Imagen"]
        TTS["speech/text_to_speech.py"]
    end

    subgraph Operator["processor/operator/"]
        BROWSER["operator_environment_browser.py\nPlaywright browser automation"]
        DESKTOP["operator_environment_computer.py\nDesktop VNC automation"]
        AGENTS_OP["operator_agent_anthropic/openai/binary.py"]
    end

    subgraph Embeddings["Search"]
        EMBED["embeddings.py\nEmbeddingsModel (bi-encoder)\nCrossEncoderModel (reranker)"]
        TEXT_SEARCH["search_type/text_search.py\nQuery → embed → pgvector ANN\n→ cross-encoder rerank"]
        FILTERS["search_filter/\ndate · file · word filters"]
    end
```

---

## 4. Frontend Architecture

### 4.1 Next.js App Router Structure

```mermaid
flowchart TD
    LAYOUT["app/layout.tsx\nRootLayout · ThemeProvider · CSP · Fonts"]

    LAYOUT --> PAGE_HOME["app/page.tsx\nLanding / Redirect"]
    LAYOUT --> PAGE_CHAT["app/chat/page.tsx\nMain chat interface"]
    LAYOUT --> PAGE_AGENTS["app/agents/page.tsx\nAgent browser + creator"]
    LAYOUT --> PAGE_AUTO["app/automations/page.tsx\nScheduled task manager"]
    LAYOUT --> PAGE_SEARCH["app/search/page.tsx\nSemantic document search"]
    LAYOUT --> PAGE_SETTINGS["app/settings/page.tsx\nUser + model preferences"]
    LAYOUT --> PAGE_SHARE["app/share/chat/\nPublic conversation viewer"]
```

### 4.2 Chat Page Component Tree

```mermaid
flowchart TD
    CHAT_PAGE["chat/page.tsx"]

    CHAT_PAGE --> APP_SIDEBAR["AppSidebar\nConversation list · Nav"]
    CHAT_PAGE --> CHAT_SIDEBAR["ChatSidebar\nFile filters · Context"]
    CHAT_PAGE --> CHAT_HISTORY["ChatHistory\nScrollable message list"]
    CHAT_PAGE --> CHAT_INPUT["ChatInputArea\nTextarea · Attach · Submit"]

    CHAT_HISTORY --> CHAT_MSG["ChatMessage\nMarkdown · Code · Images\nMermaid · Excalidraw"]
    CHAT_HISTORY --> TRAIN_OF_THOUGHT["TrainOfThought\nStatus · Thinking stream"]
    CHAT_HISTORY --> REF_PANEL["ReferencePanel\nDocument · Web citations"]

    CHAT_MSG --> MERMAID_COMP["Mermaid renderer"]
    CHAT_MSG --> EXCALI["Excalidraw canvas"]
    CHAT_MSG --> CODE_BLOCK["Syntax-highlighted code\n(highlight.js)"]
    CHAT_MSG --> KATEX["KaTeX math renderer"]

    CHAT_INPUT --> MODEL_SEL["modelSelector.tsx\nChat model picker"]
    CHAT_INPUT --> SUGGESTIONS["Suggestions\nStarter prompts"]
```

### 4.3 SSE Streaming State Machine (Frontend)

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Streaming : user submits query
    Streaming --> CollectingThought : chunk.type == "thought"
    CollectingThought --> Streaming : next chunk
    Streaming --> CollectingStatus : chunk.type == "status"
    CollectingStatus --> Streaming : next chunk
    Streaming --> ApplyingRefs : chunk.type == "references"
    ApplyingRefs --> Streaming : next chunk
    Streaming --> ApplyingMeta : chunk.type == "metadata"
    ApplyingMeta --> Streaming : next chunk
    Streaming --> Rendering : chunk.type == "message"
    Rendering --> Streaming : more chunks
    Streaming --> Done : END_EVENT received
    Done --> Idle
```

---

## 5. Chat Request & Streaming Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Next.js Frontend
    participant API as FastAPI /api/chat
    participant DIRECTOR as Chat Director
    participant RESEARCH as Research Loop
    participant LLM as LLM Provider
    participant DB as PostgreSQL + pgvector

    User->>FE: types message + hits send
    FE->>API: POST /api/chat (query, conversation_id, command)
    API->>DB: load conversation history
    API->>DIRECTOR: agenerate_chat_response()

    Note over DIRECTOR: Classify intent / command

    alt /research command or complex query
        DIRECTOR->>RESEARCH: research() multi-iteration loop
        loop Until done or max iterations
            RESEARCH->>LLM: apick_next_tool() → tool selection
            RESEARCH->>DB: search_documents() via pgvector
            RESEARCH->>LLM: read_webpages / search_online
            RESEARCH->>LLM: run_code() → Terrarium sandbox
            RESEARCH-->>FE: SSE {type:"status", data:"..."}
        end
    else /notes command
        DIRECTOR->>DB: semantic search (pgvector ANN + rerank)
        DB-->>DIRECTOR: ranked document chunks
    else /online command
        DIRECTOR->>LLM: generate_online_subqueries()
        DIRECTOR->>LLM: search_online / read_webpages
    else /code command
        DIRECTOR->>LLM: generate_python_code()
        DIRECTOR->>LLM: execute_sandboxed_python() → Terrarium
    end

    DIRECTOR->>LLM: agenerate_chat_response() with context
    loop Streaming tokens
        LLM-->>API: token chunk
        API-->>FE: SSE {type:"message", data:"token"}
    end
    API-->>FE: SSE {type:"references", data:{...}}
    API-->>FE: SSE {type:"metadata", data:{conversationId, turnId}}
    API-->>FE: END_EVENT
    API->>DB: save_to_conversation_log()
    FE->>FE: render final message + citations
```

---

## 6. Content Ingestion Pipeline

```mermaid
flowchart TD
    subgraph Sources["Upload / Sync Sources"]
        UPLOAD["File Upload\nPDF · DOCX · MD · Org · Images"]
        NOTION_SRC["Notion Integration\nPages + Databases"]
        GITHUB_SRC["GitHub Repos\nMarkdown · Code files"]
        COMPUTER_SRC["Local Computer\nFile system indexing"]
    end

    subgraph Parsers["Content Parsers  (processor/content/)"]
        PDF_PARSE["pdf/ → text + page refs"]
        DOCX_PARSE["docx/ → paragraphs"]
        MD_PARSE["markdown/ → AST → text"]
        ORG_PARSE["org_mode/ → orgnode"]
        IMG_PARSE["images/ → vision LLM caption"]
        NOTION_PARSE["notion/ → blocks → text"]
        GH_PARSE["github/ → file tree → text"]
    end

    subgraph Chunking["Chunking + Metadata  (text_to_entries.py)"]
        CHUNK["Split into Entry chunks\nheading · file_path · file_type\nhashed_value · corpus_id"]
    end

    subgraph Embedding["Embedding  (embeddings.py)"]
        BI_ENC["Bi-Encoder\nthenlper/gte-small (default)\nor remote inference endpoint"]
        VECTOR["VectorField (pgvector)\ndimensions match model"]
    end

    subgraph Storage["Storage  (PostgreSQL)"]
        ENTRY_TBL["Entry table\nraw · compiled · embeddings\nfile_source · file_type · url"]
        FILE_OBJ["FileObject table\nfull raw text"]
    end

    Sources --> Parsers
    Parsers --> Chunking
    Chunking --> BI_ENC
    BI_ENC --> VECTOR
    VECTOR --> ENTRY_TBL
    Chunking --> FILE_OBJ
```

---

## 7. Deep Research Loop

```mermaid
flowchart TD
    START(["User query with /research"])
    PICK["apick_next_tool()\nLLM selects next action"]

    subgraph Tools["Available Tools"]
        T1["search_documents\npgvector semantic search"]
        T2["search_online\nSearXNG · Serper · Exa"]
        T3["read_webpages\nFirecrawl · Olostep · Direct"]
        T4["run_code\nPython → Terrarium / E2B"]
        T5["mcp_tools\nExternal MCP servers"]
        T6["operate_computer\nBrowser / Desktop automation"]
    end

    EXEC["execute_tool() (parallel-capable)\nCollect results + status messages"]
    HISTORY["construct_iteration_history()\nBuild tool-chat context"]
    CHECK{{"Termination?\ntool == Text\nor max iterations"}}
    SYNTH["agenerate_chat_response()\nFinal synthesis with all context"]
    DONE(["SSE stream final answer"])

    START --> PICK
    PICK --> T1 & T2 & T3 & T4 & T5 & T6
    T1 & T2 & T3 & T4 & T5 & T6 --> EXEC
    EXEC --> HISTORY
    HISTORY --> CHECK
    CHECK -->|"No — continue"| PICK
    CHECK -->|"Yes — synthesise"| SYNTH
    SYNTH --> DONE
```

---

## 8. Database Schema

```mermaid
erDiagram
    KhojUser {
        uuid UUID PK
        username string
        email string
        phone_number string
        verified_email bool
    }

    Subscription {
        id int PK
        type string
        is_recurring bool
        renewal_date datetime
    }

    ChatModel {
        id int PK
        name string
        model_type string
        max_prompt_size int
        vision_enabled bool
        price_tier string
    }

    Agent {
        id int PK
        name string
        slug string
        personality text
        input_tools array
        output_modes array
        privacy_level string
        style_color string
        style_icon string
    }

    Conversation {
        id UUID PK
        conversation_log jsonb
        slug string
        title string
        file_filters jsonb
    }

    Entry {
        id int PK
        raw text
        compiled text
        embeddings vector
        file_type string
        file_source string
        file_path string
        hashed_value string
        corpus_id UUID
    }

    UserMemory {
        id int PK
        raw text
        embeddings vector
    }

    SearchModelConfig {
        id int PK
        bi_encoder string
        cross_encoder string
        bi_encoder_confidence_threshold float
    }

    McpServer {
        id int PK
        name string
        path string
    }

    KhojUser ||--o{ Conversation : "has"
    KhojUser ||--o{ Entry : "owns"
    KhojUser ||--o{ UserMemory : "has"
    KhojUser ||--|| Subscription : "has"
    KhojUser ||--o{ Agent : "creates"
    Conversation }o--|| Agent : "uses"
    Entry }o--|| SearchModelConfig : "indexed_by"
    UserMemory }o--|| SearchModelConfig : "indexed_by"
    Agent ||--|| ChatModel : "uses"
```

---

## 9. API Surface

### Core Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/search` | Semantic document search |
| `POST` | `/api/transcribe` | Speech-to-text (Whisper) |
| `GET` | `/api/settings` | User + server config |
| `GET` | `/api/v1/user` | Current user info |
| `DELETE` | `/api/self` | Delete account |

### Chat

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/chat` | **SSE stream** — main chat endpoint |
| `GET` | `/api/chat/stats` | Conversation count |
| `GET` | `/api/chat/export` | Export conversation history |
| `GET/POST/DELETE` | `/api/chat/conversation` | Conversation CRUD |
| `GET/POST/DELETE` | `/api/chat/conversation/file-filters/{id}` | File scoping |

### Agents

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/agents` | List agents |
| `POST` | `/api/agents` | Create agent |
| `PATCH/DELETE` | `/api/agents/{slug}` | Update / delete agent |

### Content Ingestion

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/content/files` | Upload documents |
| `DELETE` | `/api/content/file` | Remove indexed file |
| `GET` | `/api/content/size` | Index size |
| `GET` | `/api/content/computer` | List computer files |

### Automations

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/automation` | List scheduled tasks |
| `POST` | `/api/automation` | Create automation (cron) |
| `DELETE` | `/api/automation` | Delete automation |

### SSE Event Types (Chat Stream)

```
START_LLM_RESPONSE   — stream begin sentinel
thought              — chain-of-thought token (displayed in TrainOfThought)
status               — tool execution status message
message              — LLM output token
references           — document/web citations { context, onlineContext, codeContext }
metadata             — { conversationId, turnId }
usage                — token usage stats
END_LLM_RESPONSE     — token stream done
END_RESPONSE         — full response finalised (save to DB)
```

---

## 10. Deployment Stack

```mermaid
flowchart LR
    subgraph DockerCompose["docker-compose.yml"]
        direction TB

        DB["database\npgvector/pgvector:pg15\nPort 5432"]
        SANDBOX["sandbox\nkhoj-ai/terrarium\nPort 8080"]
        SEARXNG["search\nsearxng/searxng\nPort 8080"]
        COMPUTER["computer\nkhoj-ai/khoj-computer\nPort 5900 (VNC)"]
        SERVER["server\nghcr.io/khoj-ai/khoj:latest\nPort 42110"]
    end

    subgraph Volumes["Named Volumes"]
        V1["khoj_db — PostgreSQL data"]
        V2["khoj_models — HuggingFace / torch cache"]
        V3["khoj_config — ~/.khoj/"]
        V4["khoj_search — SearXNG config"]
        V5["khoj_computer — operator home dir"]
    end

    INTERNET["Internet / Reverse Proxy"] -->|"HTTPS :42110"| SERVER
    SERVER -->|":5432"| DB
    SERVER -->|":8080"| SANDBOX
    SERVER -->|":8080"| SEARXNG
    SERVER -->|":5900"| COMPUTER

    DB --- V1
    SERVER --- V2
    SERVER --- V3
    SEARXNG --- V4
    COMPUTER --- V5
```

### Production: Gunicorn + Uvicorn Workers

```
gunicorn khoj.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:42110
```

---

## 11. Environment Variables

| Variable | Required | Description |
|---|---|---|
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | ✅ | PostgreSQL connection |
| `KHOJ_DJANGO_SECRET_KEY` | ✅ | Django secret key |
| `KHOJ_ADMIN_EMAIL/PASSWORD` | ✅ | Admin account |
| `GEMINI_API_KEY` | ⭐ | Google Gemini (default model) |
| `OPENAI_API_KEY` | ⭕ | OpenAI (GPT-4o, DALL-E, Whisper) |
| `ANTHROPIC_API_KEY` | ⭕ | Anthropic (Claude) |
| `OPENAI_BASE_URL` | ⭕ | Ollama / vLLM / LMStudio base URL |
| `KHOJ_DEFAULT_CHAT_MODEL` | ⭕ | Default model name (e.g. `qwen3`) |
| `KHOJ_TERRARIUM_URL` | ⭕ | Code sandbox URL (default: `http://sandbox:8080`) |
| `KHOJ_SEARXNG_URL` | ⭕ | Web search URL (default: `http://search:8080`) |
| `SERPER_DEV_API_KEY` | ⭕ | Serper web search |
| `EXA_API_KEY` | ⭕ | Exa web search + read |
| `FIRECRAWL_API_KEY` | ⭕ | Firecrawl web scraping |
| `OLOSTEP_API_KEY` | ⭕ | Olostep high-fidelity web read |
| `KHOJ_OPERATOR_ENABLED` | ⭕ | Enable computer use (`True`/`False`) |
| `KHOJ_DOMAIN` | ⭕ | Public domain (e.g. `khoj.example.com`) |
| `KHOJ_NO_HTTPS` | ⭕ | Set `True` for HTTP-only deployments |
| `KHOJ_DEBUG` | ⭕ | Enable debug mode + Swagger UI |
| `KHOJ_TELEMETRY_DISABLE` | ⭕ | Disable telemetry (`True`/`False`) |
| `E2B_API_KEY` | ⭕ | E2B cloud code sandbox (alt to Terrarium) |

---

## 12. Getting Started

### Prerequisites

- Docker + Docker Compose
- At least one LLM API key (or a local Ollama/vLLM instance)

### Quick Start

```bash
# 1. Clone the repo
git clone https://codeberg.org/MrSrc768/Claude-Impact-Lab-Kumbh-Mela-2027-Team-21.git
cd Claude-Impact-Lab-Kumbh-Mela-2027-Team-21

# 2. Copy and edit environment config
cp .env.example .env
# At minimum set: GEMINI_API_KEY (or OPENAI_API_KEY)
# and KHOJ_DJANGO_SECRET_KEY

# 3. Start the full stack
docker compose up -d

# 4. Open the app
open http://localhost:42110
```

### Local Development (without Docker)

```bash
# Backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python src/khoj/main.py --debug --anonymous-mode

# Frontend (separate terminal)
cd src/interface/web
bun install
bun run dev        # → http://localhost:3000
```

### Frontend Build + Django Static Collection

```bash
cd src/interface/web
bun run export     # builds Next.js → copies to Django static dir
```

---

## Tech Stack Summary

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 15, TypeScript, Tailwind CSS, Radix UI, shadcn/ui, Bun |
| **Backend** | FastAPI, Django 5.1, Python 3.10–3.12 |
| **Server** | Uvicorn (dev) / Gunicorn + UvicornWorker (prod) |
| **Database** | PostgreSQL 15 + pgvector |
| **Search** | sentence-transformers (bi-encoder) + cross-encoder reranking |
| **Scheduling** | APScheduler + django-apscheduler |
| **Code Sandbox** | Terrarium (self-hosted) / E2B (cloud) |
| **Web Search** | SearXNG (self-hosted) / Serper / Exa / Firecrawl |
| **Streaming** | Server-Sent Events (SSE) via FastAPI `StreamingResponse` |
| **Auth** | Django auth + Google OAuth + Magic Link email |
| **Container** | Docker Compose (5 services) |

---

*Generated for Claude Impact Lab — Kumbh Mela 2027 — Team 21*
