# Agent Orchestrator

[![CI](https://github.com/maurosimoes78/agent-orchestrator/actions/workflows/ci.yml/badge.svg)](https://github.com/maurosimoes78/agent-orchestrator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A **controller–worker orchestrator for LLM agents** with a live Kanban board.

An *architect* model breaks a task into small micro-tickets, dispatches each one to a
smaller *worker* model, and reviews what comes back. Every state change is streamed to the
browser over Server-Sent Events, so the cards move across the board on their own:
**Backlog → In progress → Review → Done**.

I built it to explore a pattern I find practical: a strong (often hosted) model does the
planning and the judging, while cheap local models do the bulk of the work. The providers
are pluggable, and a **deterministic fake provider** runs the whole thing — demo and tests —
without an API key or a GPU.

## Highlights

- **FastAPI + LangGraph** backend; the run workflow is a small state graph
  (`plan → dispatch → finalize`).
- **React + Vite + TypeScript** frontend fed by **Server-Sent Events**.
- **Pluggable providers**: OpenAI-compatible APIs (OpenAI, Ollama, llama.cpp server, vLLM…),
  the Anthropic Messages API, or the built-in fake. Architect and worker are configured
  independently.
- **Review loop**: rejected work goes back to *In progress* with the reviewer's feedback, up
  to `MAX_ATTEMPTS`; after that the ticket is marked failed instead of looping forever.
- **Bounded concurrency** for workers, shared by every run, so a single local GPU is not
  overwhelmed.
- Fully typed (`mypy --strict`, `tsc --strict`), tested with **pytest** and **vitest**, and
  checked in CI.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React board<br/>boardReducer]
    end

    subgraph Backend[FastAPI backend]
        API[REST API<br/>/api/runs]
        SSE[SSE stream<br/>/api/runs/:id/events]
        ORC[Orchestrator<br/>Facade]
        subgraph Graph[LangGraph pipeline]
            P[plan] --> D[dispatch] --> F[finalize]
        end
        DSP[Dispatcher<br/>Command invoker]
        CMD[ProcessTicketCommand]
        ARC[ArchitectAgent]
        WRK[WorkerAgent]
        BUS[(EventBus<br/>Observer)]
        FAC[ProviderFactory]
    end

    subgraph Providers[LLMProvider Strategy]
        FAKE[Fake]
        OAI[OpenAI-compatible<br/>OpenAI / Ollama / llama.cpp]
        ANT[Anthropic]
    end

    UI -- POST task --> API --> ORC --> Graph
    P -- plan --> ARC
    D --> DSP --> CMD
    CMD -- execute --> WRK
    CMD -- review --> ARC
    ARC & WRK --> Providers
    FAC -. builds .-> Providers
    CMD -- ticket changed --> BUS
    Graph -- run changed --> BUS
    BUS --> SSE -- events --> UI
```

### Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> Backlog
    Backlog --> InProgress: start
    InProgress --> Review: submit
    Review --> Done: approve
    Review --> InProgress: reject (attempts left)
    Review --> Failed: reject (no attempts left)
    Backlog --> Failed: error
    InProgress --> Failed: error
    Review --> Failed: error
    Done --> [*]
    Failed --> [*]
```

Failed tickets are shown in the *Done* column with a red marker.

### Design patterns

Each pattern is named in the code where it lives.

| Pattern | Where | Why |
|---|---|---|
| **Strategy** | `providers/base.py` (`LLMProvider`) | Agents depend on one interface; any backend can play any role. |
| **Template Method** | `providers/http.py` (`HttpChatProvider`) | One request/response/error path; subclasses only describe the wire format. |
| **Factory** | `providers/factory.py` | Builders registered by kind; a new backend is one `register` call. |
| **State** | `domain/ticket.py` | Each lifecycle stage decides which transitions are legal. |
| **Command** | `dispatch/commands.py` | One object per ticket's work/review loop, queued by the dispatcher. |
| **Observer** | `events/bus.py` | Domain changes are published once; the SSE streams subscribe. |
| **Adapter** | `api/sse.py` (`QueueSubscriber`) | Turns synchronous bus callbacks into an asyncio queue the SSE generator awaits. |
| **Facade** | `workflow/orchestrator.py` | The API sees `start`, `get` and `runs`, not the graph. |

`container.py` is the backend's composition root and `main.tsx` the frontend's: they are
the only places that pick concrete classes.

## Quick start

Requirements: Python 3.11+ and Node.js 20+.

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
FAKE_DELAY_SECONDS=0.6 python -m orchestrator    # http://127.0.0.1:8000
```

### 2. Frontend (development)

```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173, proxies /api to :8000
```

### Single process

Build the UI once and let the backend serve it:

```bash
cd frontend && npm run build
cd ../backend && FRONTEND_DIST=../frontend/dist FAKE_DELAY_SECONDS=0.6 python -m orchestrator
```

Then open http://127.0.0.1:8000.

## The demo

With no configuration both roles use the fake provider. Submit the example task:

> Build a URL shortener. Store links in SQLite. Expose a REST API. Add rate limiting. Write tests

1. The architect turns each sentence into a ticket, and five cards appear in **Backlog**.
   A single-sentence task gets a four-step template instead (requirements, design,
   implementation, tests).
2. Two workers (`WORKER_CONCURRENCY=2`) pick up tickets; the cards slide into
   **In progress**, then **Review**.
3. The fake deliberately hands in a *draft* for about one ticket in three. The reviewer
   rejects it, the card jumps back to **In progress** with the feedback shown on it, and
   the second attempt is approved. The badge on the card shows `2/2` attempts.
4. Every card ends in **Done** and the run status turns *completed*.

The fake is fully deterministic: the same task always produces the same tickets, the same
reworks and the same final board, which is what makes the end-to-end tests reliable.
`FAKE_DELAY_SECONDS` only slows it down so the movement is visible.

You can watch the raw stream too:

```bash
RUN=$(curl -s -X POST localhost:8000/api/runs -H 'Content-Type: application/json' \
      -d '{"task":"Add login. Add logout. Write docs"}' | python -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -N localhost:8000/api/runs/$RUN/events
```

## Using real models

Each role reads its own variables (`ARCHITECT_*` and `WORKER_*`); see
[`.env.example`](.env.example) for every setting, including `LOG_LEVEL` and the frontend's
`VITE_API_BASE_URL` (only needed when the UI is served from another origin).

| Provider | `*_PROVIDER` | Defaults |
|---|---|---|
| Deterministic fake | `fake` | — |
| OpenAI (or any compatible API) | `openai` | base URL `https://api.openai.com/v1`; needs `*_MODEL` |
| Ollama | `ollama` | base URL `http://localhost:11434/v1`; needs `*_MODEL` |
| llama.cpp server | `llamacpp` | base URL `http://localhost:8080/v1`, model `local` |
| Anthropic | `anthropic` | base URL `https://api.anthropic.com/v1`; needs `*_MODEL` and `*_API_KEY` |

Example: a hosted architect with a local worker on Ollama.

```bash
export ARCHITECT_PROVIDER=anthropic
export ARCHITECT_MODEL=<model id>
export ARCHITECT_API_KEY=<your key>      # read from the environment, never stored
export WORKER_PROVIDER=ollama
export WORKER_MODEL=qwen2.5-coder:7b
export WORKER_CONCURRENCY=1
python -m orchestrator
```

Model replies are parsed leniently (JSON inside prose or Markdown fences is fine). While
working, a provider error or an unreadable reply fails only that ticket and the rest of the
run carries on; the run then ends as *failed* with "n of m tickets failed". An unusable plan
fails the whole run, since there is nothing to dispatch.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Liveness and version. |
| `GET` | `/api/config` | Providers in use and orchestration limits. |
| `POST` | `/api/runs` | Start a run: `{"task": "..."}` → `202` with the run. |
| `GET` | `/api/runs` | Run summaries. |
| `GET` | `/api/runs/{id}` | A run with its tickets. |
| `GET` | `/api/runs/{id}/events` | SSE stream: one `run.snapshot`, then `ticket.updated` / `run.updated` events; closes when the run ends. |

Events are full snapshots of the changed object, so the client simply upserts by id and a
replayed event is harmless.

## Project layout

```
backend/
  src/orchestrator/
    domain/      ticket state machine, run, events
    events/      event bus (Observer) and notifier
    providers/   LLMProvider strategy, HTTP providers, fake, factory
    agents/      prompts, reply parsing, architect and worker roles
    dispatch/    ticket command and dispatcher
    workflow/    LangGraph pipeline, run registry, orchestrator facade
    api/         FastAPI app and SSE stream
    config.py    settings from the environment
    container.py composition root
  tests/         pytest suite (unit + API end to end with the fake provider)
frontend/
  src/
    api/         HTTP + EventSource client
    state/       board reducer
    hooks/       useRunBoard
    components/  Board, TicketCard, TaskForm
```

## Development

```bash
# backend
cd backend
ruff check src tests && ruff format --check src tests
mypy src
pytest

# frontend
cd ../frontend
npm run typecheck
npm test
npm run build
```

## Limitations and next steps

- Runs live in memory; restarting the server forgets them. A repository interface is in
  place (`RunRegistry`) for a persistent implementation.
- Tickets are independent; the planner does not yet express dependencies between them.
- Worker output is text. Tool use (running code, editing files) is the natural next step.

## License

[MIT](LICENSE) © 2026 Mauro Simoes
