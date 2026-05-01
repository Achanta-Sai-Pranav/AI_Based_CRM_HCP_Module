# AI-First CRM HCP Module

AI-first CRM module for logging healthcare professional (HCP) interactions.
The assistant parses natural-language notes, updates structured interaction state, validates completeness, and supports saving interaction records to MySQL.

## Project Description

This project is an AI-first CRM interaction logging module designed for pharma field workflows. Instead of manually filling a long form first, users describe an HCP interaction in natural language and the assistant converts that input into structured CRM data. The system supports iterative corrections, follow-up suggestions, summary generation, and follow-up email drafting, while preserving a reviewable structured state that can be validated and saved to MySQL.

## What This Project Does

- Provides a split-screen UI:
  - Left: structured HCP interaction form.
  - Right: AI assistant chat.
- Uses a LangGraph workflow to choose one tool per message and generate field-level patches.
- Applies minimal updates to the current interaction draft without wiping unrelated fields.
- Tracks completeness (`hcp_name`, `interaction_type`, `date`, `topics_discussed`) and returns validation hints.
- Persists finalized drafts and chat transcripts to MySQL.

## Core Features

- AI-first interaction capture from free-text rep notes.
- Intent routing across logging, correction, follow-up suggestions, material/sample management, summary generation, and follow-up email drafting.
- Robust normalization for inconsistent LLM outputs (stringified JSON, numeric strings, loose arrays/objects).
- Relative date/time handling (`today`, `yesterday`, `7:30 PM` -> normalized formats).
- Session-based draft state with TTL in an in-memory store.
- REST endpoints for current draft, save, and retrieve/update saved interactions.

## Tech Stack

- Frontend: React 18, Redux Toolkit, TypeScript, Vite, Vitest
- Backend: FastAPI, Pydantic v2, SQLAlchemy 2.x, PyMySQL
- AI orchestration: LangGraph + LangChain Groq
- Database: MySQL 8+

## Repository Layout

```text
CRM/
|-- backend/
|   |-- app/
|   |   |-- ai/                  # LangGraph agent, prompts, tool logic, normalization
|   |   |-- api/routes/          # /api/chat and /api/interaction endpoints
|   |   |-- core/                # settings + DB engine/session
|   |   |-- models/              # SQLAlchemy ORM models
|   |   |-- repositories/        # persistence mapping layer
|   |   |-- schemas/             # Pydantic API/domain contracts
|   |   |-- services/            # orchestration between API, agent, and repository
|   |   |-- utils/               # patch merge + date/time normalization
|   |-- migrations/              # SQL DDL scripts
|   |-- tests/                   # backend tests
|-- frontend/
|   |-- src/
|   |   |-- components/          # split layout, form card, chat panel, status pills
|   |   |-- features/            # Redux slices (chat/interaction/ui)
|   |   |-- services/            # API client
|   |   |-- types/               # TS domain models
|   |   |-- styles/              # app styling
|-- requirements.txt             # backend Python deps
|-- README.md
```

## Architecture

### End-to-end flow

1. User sends a chat message from the assistant panel.
2. Frontend calls `POST /api/chat` with `session_id` and `message`.
3. Backend `InteractionService` loads current session draft from in-memory session store.
4. LangGraph agent runs:
   - `intent_router`
   - `tool_executor`
   - `state_reducer`
   - `response_writer`
5. Tool output is converted to an `InteractionPatch` and merged into current state.
6. Completeness + warnings are recomputed.
7. API returns:
   - assistant text
   - tool result(s)
   - updated `current_interaction`
   - `last_updated_fields`
   - `validation`
8. Frontend Redux updates the left form automatically.

### Agent routing and tools

The router chooses one tool per message:

- `log_interaction`
- `edit_interaction`
- `suggest_followup_actions`
- `manage_materials_samples`
- `summarize_interaction`
- `draft_followup_email`
- `validate_interaction_completeness`

Routing behavior includes fallback keyword heuristics (e.g., correction phrases -> edit tool) if structured routing fails.

## Data Model

### Interaction draft state

Primary object: `InteractionState`

Notable fields:

- Core details: `hcp_name`, `interaction_type`, `date`, `time`, `topics_discussed`, `sentiment`, `outcomes`
- Lists: `attendees`, `materials_shared`, `samples_distributed`, `follow_up_actions`
- AI outputs: `follow_up_email_draft`, `conversation_summary`, `extracted_entities`
- Metadata: `confidence`, `completeness`, `raw_inputs`

### Completeness rules

Required fields:

- `hcp_name`
- `interaction_type`
- `date`
- `topics_discussed`

### Persistence tables

- `hcp_interactions`
- `interaction_attendees`
- `interaction_materials`
- `interaction_samples`
- `interaction_followups`
- `conversation_messages`

## Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- MySQL 8+
- Groq API key

### 1) Backend dependencies

From repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2) Frontend dependencies

```powershell
cd frontend
npm install
```

### 3) Environment variables

Create `.env` in repository root with:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_PRIMARY_MODEL=gemma2-9b-it
GROQ_CONTEXT_MODEL=llama-3.3-70b-versatile
GROQ_TEMPERATURE=0.1

MYSQL_USER=root
MYSQL_PASSWORD=root
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DB=ai_crm_hcp

CORS_ORIGINS=http://localhost:5173
SESSION_TTL_MINUTES=180
```

Variable notes:

- `CORS_ORIGINS` supports comma-separated values.
- Backend settings read `.env` from root or parent-relative paths defined in `SettingsConfigDict`.
- `GROQ_API_KEY` is required at runtime; backend will raise if missing.

### 4) Database setup

Create DB:

```sql
CREATE DATABASE ai_crm_hcp;
```

Apply initial schema:

```powershell
C:\Windows\System32\cmd.exe /c "mysql -u root -p ai_crm_hcp < backend\migrations\001_initial.sql"
```

Notes:

- `002_add_followup_email_draft.sql` is only needed for older DBs that were created before this column existed.
- Backend startup also runs `Base.metadata.create_all()` for local convenience, but SQL migrations are the recommended source of truth.

### 5) Run backend

```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

Backend URLs:

- API base: `http://localhost:8000/api`
- Health: `http://localhost:8000/health`

### 6) Run frontend

In a new terminal:

```powershell
cd frontend
npm run dev
```

Frontend URL:

- `http://localhost:5173`

## API Reference

All API routes are prefixed by `/api`.

### `POST /api/chat`

Send one user message to the assistant.

Request:

```json
{
  "session_id": "sess-123",
  "message": "Met Dr. Smith today and discussed Product X efficacy."
}
```

Response shape:

```json
{
  "assistant_message": "Interaction logged successfully! ...",
  "tool_results": [
    {
      "tool_name": "Log Interaction",
      "patch": { "hcp_name": "Dr. Smith" },
      "updated_fields": ["hcp_name", "raw_inputs"],
      "reasoning_note": "...",
      "confidence": 0.9,
      "warnings": []
    }
  ],
  "current_interaction": { "...": "InteractionState" },
  "last_updated_fields": ["hcp_name", "date"],
  "validation": {
    "missing_fields": ["topics_discussed"],
    "warnings": [],
    "is_complete": false
  }
}
```

### `GET /api/interaction/current?session_id=...`

Returns the current in-memory draft for the session.

### `PUT /api/interaction/current`

Replaces current in-memory draft for a session.

Request:

```json
{
  "session_id": "sess-123",
  "interaction": { "...": "InteractionState" }
}
```

### `POST /api/interaction/save`

Persists current session draft + conversation messages.

Request:

```json
{
  "session_id": "sess-123"
}
```

Response:

```json
{
  "interaction_id": 42,
  "status": "saved"
}
```

### `GET /api/interaction/{interaction_id}`

Returns one persisted interaction mapped back to `InteractionState`.

### `PUT /api/interaction/{interaction_id}`

Updates one persisted interaction from full `InteractionState` payload.

## Frontend Behavior

- Session ID is generated once and stored in browser local storage key: `crm_hcp_session_id`.
- On app load, frontend fetches current draft via `fetchCurrentInteractionThunk`.
- Chat message send triggers `sendChatMessageThunk`; successful response hydrates the form state.
- AI-updated fields are highlighted using `last_updated_fields`.
- Validation banner appears when required fields are missing.

Current implementation notes:

- Manual form editing is enabled by default in state (`manualOverrideEnabled: true`).
- Save thunk and status pill component exist, but save/status controls are not currently wired into visible layout components.

## Testing

### Backend tests

```powershell
cd backend
pytest -q
```

Current result (May 1, 2026):

- `18 passed`

### Frontend tests

```powershell
cd frontend
npm run test -- --run
```

Current result (May 1, 2026):

- `2 test files passed`, `2 tests passed`

## Troubleshooting

- `GROQ_API_KEY is missing`:
  - Add `GROQ_API_KEY` to `.env` and restart backend.
- Frontend cannot reach backend:
  - Ensure backend is running at `http://localhost:8000` or set `VITE_API_BASE_URL`.
- CORS errors:
  - Add frontend origin to `CORS_ORIGINS` in `.env`.
- Date/time warnings:
  - Prefer `YYYY-MM-DD` and `HH:MM` (24-hour).
- PowerShell `npm.ps1 cannot be loaded`:
  - Run npm commands through `cmd` if execution policy blocks scripts.

## Known Limitations

- Session store is in-memory only (single-process, non-durable).
- No authentication or user ownership boundaries on API routes.
- No distributed checkpointer/queue for multi-instance deployments.
- Persistence migration flow is SQL-file based; no Alembic migration runner configured.

## Production Hardening Suggestions

- Replace in-memory session store with Redis or DB-backed state.
- Add authN/authZ and tenant/user scoping for sessions/interactions.
- Add structured telemetry (tool calls, confidence, warnings, latency).
- Add API rate limits and request tracing.
- Add CI pipelines for backend/frontend tests and linting.
- Add containerization and environment-specific config management.

## Example Prompts

- `Met Dr. Smith today and discussed Product X efficacy. Sentiment was positive and I shared brochures.`
- `Actually, change sentiment to neutral and HCP name to Dr. John Smith.`
- `Add 3 Product X samples with ID PX-01.`
- `Suggest follow-up actions for this interaction.`
- `Draft a follow-up email to Dr. Smith.`
- `Summarize this interaction for CRM entry.`
- `Check if this interaction is complete.`
