# AI Job Application Copilot

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com/)
[![LangChain](https://img.shields.io/badge/LangChain-0.3-orange)](https://www.langchain.com/)
[![Gemini](https://img.shields.io/badge/Gemini-2.5%20Flash-4285F4)](https://ai.google.dev/)

An **agentic AI career assistant** that remembers your goals, analyzes resumes and job descriptions, tracks applications, prepares you for interviews, recommends skills to learn, and generates cover letters. Unlike a simple chatbot, a **LangChain agent** decides which tool to call based on your request.

---

## Table of contents

- [What it does](#what-it-does)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Agent and tools](#agent-and-tools)
- [Memory and RAG](#memory-and-rag)
- [Project structure](#project-structure)
- [Prerequisites](#prerequisites)
- [How to run](#how-to-run)
- [Docker](#docker)
- [Publish to GitHub](#publish-to-github)
- [API reference](#api-reference)
- [Example workflows](#example-workflows)
- [Configuration](#configuration)
- [Testing](#testing)
- [Security](#security)
- [Roadmap](#roadmap)

---

## Web UI

A built-in **single-page web app** is served at the root URL when the server is running:

| Section | Features |
|---------|----------|
| **Chat** | Agent conversation with tool chips, quick prompts |
| **Documents** | Drag-and-drop resume & job description upload |
| **Career Tools** | Match score, skill gaps, cover letter, interview prep |
| **Applications** | Add and list job applications |
| **Career Profile** | View stored goals, skills, and preferences |
| **Mock Interview** | Question → answer → AI evaluation loop with saved history |
| **About** | Credits and project information |
| **Profiles** | Name on first visit; switch or add profiles per device (isolated memory) |

Files live in `static/` (`index.html`, `css/app.css`, `js/app.js`).

---

## What it does

| Capability | Description |
|------------|-------------|
| **Resume analysis** | Upload PDF/DOCX; extract skills, experience, education, projects, certifications |
| **Job description analysis** | Parse required/preferred skills, responsibilities, experience requirements |
| **Match scoring** | Compare resume vs JD — score, strengths, weaknesses, missing skills |
| **Skill gap analysis** | Learning roadmap, certifications, technologies to learn |
| **Interview coach** | 80–90% JD-focused, 10–20% resume deep-dive, behavioral always included |
| **Mock interview** | Simulated interview with answer evaluation and per-user history |
| **Multi-user isolation** | Separate memory, documents, applications, and vectors per `user_id` |
| **Application tracker** | Track company, role, status, dates, notes |
| **Company research** | Overview, products, industry, news (LLM-based; ready for search APIs) |
| **Cover letters** | ATS-friendly, personalized letters from resume + JD |
| **Career memory** | Goals, preferred roles, locations, technologies, skills |
| **Conversation history** | Multi-turn chat with context injected into the agent |
| **RAG** | Retrieve facts from uploaded documents via ChromaDB |

---

## Tech stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.12+ |
| API | FastAPI, Uvicorn |
| Agent | LangChain (tool-calling agent) |
| LLM | Google Gemini 2.5 Flash |
| Embeddings | Google Generative AI Embeddings |
| Vector DB | ChromaDB (per-user collections) |
| Persistence | SQLite (`data/copilot.db`) — upgrade path: PostgreSQL |
| Documents | PyPDF, python-docx |
| Schemas | Pydantic v2 |
| Config | python-dotenv, pydantic-settings |
| Package manager | Poetry |
| Tests | pytest |

---

## Architecture

### High-level system flow

```mermaid
flowchart TB
    subgraph Client
        U[User / Browser / CLI]
    end

    subgraph API["FastAPI (main.py)"]
        E1["/resume/upload"]
        E2["/job/upload"]
        E3["/chat"]
        E4["/analyze"]
        E5["Other endpoints"]
    end

    subgraph Core
        A[Career Agent]
        M[Memory Manager]
        R[Career Retriever RAG]
    end

    subgraph Tools["LangChain Tools"]
        T1[Resume Analyzer]
        T2[JD Analyzer]
        T3[Match Analyzer]
        T4[Skill Gap]
        T5[Interview Coach]
        T6[App Tracker]
        T7[Company Research]
        T8[Cover Letter]
        T9[Career Retriever]
        T10[Update Memory]
    end

    G[(Gemini 2.5 Flash)]
    C[(ChromaDB)]

    U --> API
    API --> A
    A --> M
    A --> R
    A --> Tools
    Tools --> G
    R --> C
    M --> FS[(JSON on disk)]
    A --> G
```

### Request lifecycle (`POST /chat`)

```mermaid
sequenceDiagram
    participant User
    participant API as FastAPI
    participant Mem as Memory
    participant Agent as Career Agent
    participant RAG as Chroma Retriever
    participant LLM as Gemini
    participant Tool as Tool

    User->>API: message + user_id
    API->>Mem: load profile + chat history
    API->>RAG: similarity search on message
    API->>Agent: build system prompt + history
    Agent->>LLM: plan response / tool calls
    loop Until answer ready
        LLM->>Tool: invoke tool
        Tool->>LLM: structured result
    end
    LLM->>Agent: final reply
    Agent->>Mem: save user + assistant messages
    API->>User: reply + tools_used
```

### RAG pipeline

```mermaid
flowchart LR
    D[Documents<br/>Resume / JD / Notes]
    L[Loaders<br/>PyPDF / DOCX / Text]
    S[RecursiveCharacter<br/>Text Splitter]
    E[Google Generative<br/>Embeddings]
    DB[(ChromaDB)]
    Q[User Query]
    RET[Similarity Search]
    CTX[Context injected<br/>into Agent prompt]

    D --> L --> S --> E --> DB
    Q --> RET
    DB --> RET --> CTX
```

---

## Agent and tools

The **Career Agent** (`agents/career_agent.py`) uses LangChain’s **tool-calling** pattern with Gemini. It reads your message, career profile, conversation history, and retrieved document chunks, then selects one or more tools.

```mermaid
flowchart TD
    MSG[User message]
    INTENT{Intent?}

    MSG --> INTENT
    INTENT -->|Parse resume| RA[resume_analyzer]
    INTENT -->|Parse job posting| JA[jd_analyzer]
    INTENT -->|Fit / match %| MA[match_analyzer]
    INTENT -->|What to learn| SG[skill_gap_analyzer]
    INTENT -->|Interview prep| IC[interview_coach]
    INTENT -->|Applications| AT[application_tracker]
    INTENT -->|Company info| CR[company_research]
    INTENT -->|Cover letter| CL[cover_letter_generator]
    INTENT -->|Facts from docs| RET[career_retriever]
    INTENT -->|Goals / preferences| UM[update_career_memory]

    RA --> OUT[Final answer]
    JA --> OUT
    MA --> OUT
    SG --> OUT
    IC --> OUT
    AT --> OUT
    CR --> OUT
    CL --> OUT
    RET --> OUT
    UM --> OUT
```

### Example routing

| You say | Tool used |
|---------|-----------|
| "What skills am I missing for this AI Engineer role?" | `skill_gap_analyzer` |
| "Generate a cover letter for this position." | `cover_letter_generator` |
| "What companies have I applied to?" | `application_tracker` |
| "Prepare me for tomorrow's interview." | `interview_coach` |
| "What did my resume say about Python?" | `career_retriever` |

Application statuses: `Applied`, `Interview Scheduled`, `Rejected`, `Offer Received`, `Withdrawn`.

---

## Memory and RAG

```mermaid
flowchart TB
    subgraph Memory["memory/conversation_memory.py"]
        CP[Career Profile<br/>goals, roles, skills]
        CH[Chat History<br/>Human / AI messages]
        SUM[Conversation Summary<br/>after trim]
    end

    subgraph Storage["./data/memory/"]
        P[profile.json]
        S[sessions/*.json]
    end

    CP --> P
    CH --> S
    SUM --> S

    subgraph RAGStore["./data/chroma/"]
        V[Vector collections per user]
    end
```

- **Career profile** persists across sessions (e.g. "I want to become an AI Automation Engineer").
- **Conversation memory** trims long chats and keeps a rolling summary.
- **ChromaDB** stores chunked resume/JD text for semantic search.

---

## Project structure

```
job-copilot/
├── agents/
│   └── career_agent.py      # Tool-calling agent orchestration
├── tools/
│   ├── resume_analyzer.py
│   ├── jd_analyzer.py
│   ├── match_analyzer.py
│   ├── skill_gap_analyzer.py
│   ├── interview_coach.py
│   ├── application_tracker.py
│   ├── company_research.py
│   └── cover_letter_generator.py
├── memory/
│   └── conversation_memory.py
├── retrievers/
│   └── career_retriever.py
├── prompts/
│   ├── system_prompt.py
│   ├── career_agent_prompt.py
│   ├── resume_prompt.py
│   ├── interview_prompt.py
│   └── cover_letter_prompt.py
├── models/
│   └── schemas.py           # Pydantic structured outputs
├── config/
│   └── settings.py
├── utils/
│   ├── llm.py
│   └── documents.py
├── services/
│   └── document_store.py
├── static/
│   ├── index.html           # Web UI
│   ├── css/app.css
│   └── js/app.js
├── tests/
├── main.py                  # FastAPI app + UI routes
├── agent.py                 # Agent facade
├── rag.py                   # RAG facade
├── chatbot.py               # CLI chat
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Prerequisites

1. **Python 3.12 or newer** — [python.org](https://www.python.org/downloads/)
2. **Poetry** (recommended) — [install Poetry](https://python-poetry.org/docs/#installation)
3. **Google AI API key** — [Google AI Studio](https://aistudio.google.com/apikey) for Gemini

Optional:

- **Git** — to clone the repository
- **curl** or **Postman** — to test API endpoints

---

## How to run

### Step 1 — Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/ai-job-application-copilot.git
cd ai-job-application-copilot/job-copilot
```

> If the repo root is already `job-copilot`, `cd` into that folder only.

### Step 2 — Install dependencies

**Using Poetry (recommended):**

```bash
poetry install
poetry shell
```

**Using pip (alternative):**

```bash
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install fastapi uvicorn langchain langchain-google-genai langchain-community \
  langchain-chroma langchain-text-splitters chromadb google-generativeai pypdf \
  python-docx python-dotenv python-multipart pydantic pydantic-settings aiofiles pytest pytest-asyncio httpx
```

### Step 3 — Configure environment variables

```bash
# Windows PowerShell
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `.env` and set your API key:

```env
GOOGLE_API_KEY=your_actual_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

### Step 4 — Start the API server

```bash
# With Poetry
poetry run uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Or after activating the venv
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Open in your browser:

- **Web UI (main app):** http://127.0.0.1:8000/  
- **API docs (Swagger):** http://127.0.0.1:8000/docs  
- **Health check:** http://127.0.0.1:8000/health  

### Step 5 — (Optional) Run the CLI chatbot

```bash
poetry run python chatbot.py
```

Type your message at the `You:` prompt. Enter `exit` or `quit` to stop.

### Step 6 — Typical usage order

```mermaid
flowchart LR
    A[1. Upload resume] --> B[2. Upload job description]
    B --> C[3. Chat or /analyze]
    C --> D[4. Cover letter / interview / applications]
```

1. **Upload resume** — `POST /resume/upload` (PDF or DOCX)  
2. **Upload job description** — `POST /job/upload`  
3. **Chat with the agent** — `POST /chat` (match score, skill gaps, Q&A)  
4. Use **cover letter**, **interview**, or **applications** endpoints as needed  

---

## Docker

Run the full app in a container with persistent data (SQLite, Chroma, uploads).

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2)
- Gemini API key in `.env`

### Quick start

```bash
# From the job-copilot folder
cp .env.example .env
# Edit .env — set GOOGLE_API_KEY

docker compose up --build -d
```

Open **http://localhost:8000/** (or the port set in `APP_PORT`).

### Commands

| Command | Description |
|---------|-------------|
| `docker compose up --build -d` | Build and start in background |
| `docker compose logs -f` | Follow logs |
| `docker compose down` | Stop containers |
| `docker compose down -v` | Stop and **delete** persisted data volume |
| `docker compose ps` | Container status |

### Development (hot reload)

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

Mounts your source code into the container and runs Uvicorn with `--reload`.

### Files

| File | Purpose |
|------|---------|
| `Dockerfile` | Production image (Python 3.11, Poetry, Uvicorn) |
| `docker-compose.yml` | Production-style run with named volume `career_copilot_data` |
| `docker-compose.dev.yml` | Optional dev overrides |
| `.dockerignore` | Keeps secrets and `data/` out of the image |
| `docker/entrypoint.sh` | Ensures `/app/data` subdirs exist on start |

### Data persistence

User data is stored in the Docker volume `career_copilot_data`, mounted at `/app/data` (SQLite DB, Chroma, uploads). It survives container restarts. Do not commit `data/` or `.env` to Git.

---

## Publish to GitHub

### 1. Create a repository

On GitHub, create a new repo (e.g. `ai-job-application-copilot`). Do **not** initialize with a `.gitignore` if you already have one in this project.

### 2. Initialize and push (first time)

```bash
cd job-copilot

git init
git add .
git status   # confirm .env and data/ are NOT listed
git commit -m "Initial commit: AI Job Application Copilot with Docker"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/ai-job-application-copilot.git
git push -u origin main
```

### 3. Before every push — checklist

- `.env` is **not** staged (listed in `.gitignore`)
- `data/` is **not** staged
- `poetry.lock` **is** committed (reproducible installs)
- `.env.example` **is** committed (template only, no real keys)

### 4. Clone and run elsewhere

```bash
git clone https://github.com/YOUR_USERNAME/ai-job-application-copilot.git
cd ai-job-application-copilot
cp .env.example .env
# Set GOOGLE_API_KEY in .env
docker compose up --build -d
```

---

## API reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Service health and API key status |
| `POST` | `/resume/upload` | Upload and analyze resume (multipart file) |
| `POST` | `/job/upload` | Upload and analyze job description |
| `POST` | `/chat` | Agent chat with automatic tool selection |
| `POST` | `/analyze` | Direct `match` or `skill_gap` analysis (JSON body) |
| `POST` | `/cover-letter` | Generate cover letter (form fields) |
| `POST` | `/interview` | Interview preparation package |
| `POST` | `/applications` | Add a job application |
| `GET` | `/applications` | List all applications |
| `GET` | `/career-profile` | Get stored career memory |

### `POST /chat` (JSON)

```json
{
  "message": "What skills am I missing for this role?",
  "user_id": "default",
  "session_id": null
}
```

### `POST /analyze` (JSON)

```json
{
  "analysis_type": "match",
  "user_id": "default"
}
```

`analysis_type` can be `match` or `skill_gap`. Upload resume and JD first.

### Upload resume (curl)

```bash
curl -X POST "http://127.0.0.1:8000/resume/upload" \
  -F "file=@/path/to/resume.pdf" \
  -F "user_id=default"
```

### Upload job description (curl)

```bash
curl -X POST "http://127.0.0.1:8000/job/upload" \
  -F "file=@/path/to/job_description.pdf" \
  -F "user_id=default"
```

---

## Example workflows

### Workflow A — Check fit for a role

1. Upload resume and JD.  
2. `POST /chat` with: *"How well do I match this job? Give me a score and missing skills."*  
3. Agent uses `match_analyzer` (and may use `skill_gap_analyzer` follow-up).

### Workflow B — Interview tomorrow

1. Ensure resume and JD are uploaded.  
2. `POST /chat` with: *"Prepare me for an AI Engineer interview at Acme Corp."*  
3. Or `POST /interview` with `role` and `company` form fields.

### Workflow C — Remember career goals

1. `POST /chat`: *"I want to become an AI Automation Engineer in remote roles."*  
2. Agent calls `update_career_memory`.  
3. Later: *"What should I learn next?"* — uses stored profile.

---

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_API_KEY` | — | **Required.** Gemini API key |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Chat model name |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Embeddings for Chroma RAG (not `models/embedding-001`) |
| `CHROMA_PERSIST_DIR` | `./data/chroma` | Chroma persistence path |
| `UPLOAD_DIR` | `./data/uploads` | Uploaded files |
| `MEMORY_DIR` | `./data/memory` | Legacy path; SQLite DB lives at `data/copilot.db` |
| `LOG_LEVEL` | `INFO` | Logging level |

Local data under `./data/` is **gitignored** — each developer keeps their own uploads and vectors.

---

## Testing

```bash
poetry run pytest -v
```

Tests cover Pydantic schemas, conversation memory, and application tracker (no API key required for those).

---

## Security

- **Never commit** `.env` or API keys (see `.gitignore`).  
- Use `.env.example` as a template only.  
- Logs avoid printing secrets.  
- For production: restrict CORS, add authentication, and run behind HTTPS.

---

## Multi-user architecture

The web UI creates **device-local profiles** on first visit (name prompt). Each profile gets an internal id; users switch via the sidebar dropdown — they never type ids manually.

The API accepts `user_id` (the profile's internal id). Per profile, the system isolates:

- Conversation history (SQLite)
- Career profile and agent memory (SQLite)
- Resume and job description (SQLite + Chroma `career_{user_id}`)
- Applications, cover letters, interview sessions (SQLite)

User A and User B never share context — e.g. User A’s resume stays “AI Engineer” while User B’s stays “Full Stack Developer.”

---

## Mock interview API

| Endpoint | Description |
|----------|-------------|
| `POST /interview/session/start` | Start mock session (form: `user_id`, `context`) |
| `POST /interview/session/{id}/answer` | Submit answer; returns evaluation + next question |
| `GET /interview/sessions` | List sessions for `user_id` |
| `GET /interview/sessions/{id}` | Full session with turns and evaluations |

---

## Roadmap

- [x] Docker Compose for one-command deploy  
- [ ] PostgreSQL adapter (same repository layer)  
- [ ] Live company search (Google / Tavily API) in `company_research`  
- [ ] Authentication (OAuth / API keys per user)  
- [ ] Streaming responses for `/chat`  

---

## License

MIT — see [LICENSE](LICENSE) if included in the repository.

---

## Contributing

1. Fork the repository  
2. Create a feature branch (`git checkout -b feature/my-feature`)  
3. Commit changes (`git commit -m "Add my feature"`)  
4. Push and open a Pull Request  

---

**Built with agent architecture, tool calling, memory, RAG, and structured outputs — a real-world AI career copilot, not a simple chatbot.**

---

## Credits

**Built by:** Absar Khalid

- **Email:** [mabsarkhalid@gmail.com](mailto:mabsarkhalid@gmail.com)
- **Phone:** +92 301 5483527
- **LinkedIn:** [muhammad-absar-khalid](https://www.linkedin.com/in/muhammad-absar-khalid-58aa18293)

Credits appear in the app **About** page and footer — not in AI-generated responses.
