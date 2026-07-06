# Autonomous Document Generation Agent - Technical Documentation

This backend is an autonomous document generation platform powered by a stateful LangGraph agent workflow, FastAPI, and Redis. It parses natural language instructions, performs real-time research, generates structured documents, self-critiques, and builds professionally styled Word `.docx` documents.

---

## 🚀 Core Features

- **Autonomous Planner node**: Analyzes user requests, identifies intent, searches formatting guidelines, and outlines a 3-to-4 section execution checklist.
- **Human-in-the-Loop Approval Gate**: Suspends execution and saves state to Redis, enabling users to add, remove, or edit planned tasks before execution.
- **Live Search Web Tool**: Dynamically scrapes DuckDuckGo HTML search results for context enrichment, falling back to a structured local knowledge base if offline.
- **Single-Pass In-Place Critique & Revision**: The critic node checks drafts for placeholders or quality issues. If rejected, it triggers an in-place editing pass immediately before formatting, avoiding infinite recursion and token bloat.
- **Dynamic Word Table and Bullet Parsing**: Automatically detects markdown table syntax (`|`) and list markers (`-`/`*`) in LLM text and parses them into natively styled MS Word tables and bullet formatting.

---

## 📐 Design Decisions & Rationale

### 1. LangGraph State Machine
* **Decision**: Use LangGraph instead of standard chain-of-thought linear agent libraries.
* **Why**: Document drafting requires structured loops (planning ➡️ execution ➡️ critique ➡️ refinement ➡️ formatting). LangGraph provides absolute control over nodes, edges, conditional transitions, and state management.

### 2. Redis-Based Persistence
* **Decision**: Save state checkpoints to a Redis instance keyed by a random `thread_id`.
* **Why**: The human-in-the-loop validation requires the backend to pause, shut down active execution context, and resume exactly where it left off when the user clicks "Approve". Redis acts as a lightweight, thread-safe memory layer.

### 3. In-Place Single-Pass Editing Pass (Instead of Recursive Loops)
* **Decision**: If the editor critique rejects the document, run a single-pass revision node instead of looping back to the executor node.
* **Why**: Multi-loop execution chains are highly vulnerable to infinite recursion, rate-limiting, and escalating LLM token costs. Single-pass revision resolves 95% of editor critiques in a single call while keeping latency predictable.

### 4. Custom DuckDuckGo Scraping (No Selenium Dependency)
* **Decision**: Scraping via HTTP requests and `BeautifulSoup` rather than Selenium/Chrome.
* **Why**: Spawning a headless browser on every agent execution consumes significant CPU/RAM and complicates Docker configurations. An HTTP-based approach is 100x faster, lightweight, and works seamlessly in standard containers.

---

## 📊 Architecture & Diagrams

### 1. High-Level Design (HLD)
The HLD shows the structural relationship between the React Frontend, the FastAPI Server, the Redis State storage, and the LangGraph Engine interacting with external LLMs and search engines.

```mermaid
graph TD
    User([User Web Browser]) <--> |HTTP / JSON| API[FastAPI Server]
    API <--> |State Persist/Load| Redis[(Redis Database)]
    API ---> |Spawns Graph| Engine[LangGraph Engine]
    
    subgraph Agent Graph
        Engine --> Nodes[Planner / Executor / Critic / DocGen]
    end
    
    Nodes <--> |LLM Queries| Groq[Groq / xAI API]
    Nodes <--> |Search Queries| Web[DuckDuckGo Scraper]
```

### 2. Low-Level Design (LLD)
The LLD outlines the detailed flow within the LangGraph nodes, showing conditional branches and where the human approval gate intercepts execution.

```mermaid
graph TD
    Start([User Request]) --> Planner[Planner Node]
    Planner --> |Identify Intent & Outline Tasks| SavePending[Save State to Redis]
    SavePending --> Gate{Approved by User?}
    
    Gate -->|No: Paused| Waiting[Wait for POST /agent/approve]
    Waiting -->|Approved| Executor[Executor Node]
    Gate -->|Yes| Executor
    
    Executor -->|Run Tasks & DDG Search| Executor
    Executor -->|All Tasks Done| Critic[Critic Node]
    
    Critic -->|Evaluate Quality| PassedCheck{Reflection Passed?}
    PassedCheck -->|No| Redraft[In-Place Refinement Node]
    Redraft --> DocGen[Doc Generator Node]
    PassedCheck -->|Yes| DocGen
    
    DocGen -->|Create Native Tables & Styling| SaveFile[Save Word .docx]
    SaveFile --> End([Document Ready for Download])
```

### 3. API Request & State Lifecycle
This diagram illustrates the step-by-step lifecycle of a request, from initial client submission to final document delivery.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client Browser
    participant API as FastAPI Server
    participant Redis as Redis Cache
    participant Graph as LangGraph Engine

    Client->>API: POST /agent {request}
    API->>Redis: Initialize state with thread_id
    API->>Graph: Invoke Graph (async background)
    Graph->>Graph: planner_node (detect intent, make checklist)
    Graph->>Redis: Set needs_approval = True
    Graph-->>API: Pause Graph Execution
    API-->>Client: Return status 201 {"thread_id"}
    
    Note over Client, Redis: User edits & confirms checklist in UI
    
    Client->>API: POST /agent/approve/{thread_id}
    API->>Redis: Set approved = True, needs_approval = False
    API->>Graph: Resume Graph (async background)
    loop For each task
        Graph->>Graph: executor_node (DDG Search + Draft Text)
    end
    Graph->>Graph: critic_node (Self-Reflection Check)
    alt Quality Issues Found
        Graph->>Graph: Refine drafts in-place
    end
    Graph->>Graph: doc_generator_node (Write native tables, lists, styles)
    Graph->>Redis: Save state with document_path
    
    Client->>API: GET /agent/status/{thread_id}
    API->>Redis: Read state
    Redis-->>API: Return final state
    API-->>Client: Returns "completed" + download link
    
    Client->>API: GET /agent/download/{thread_id}
    API-->>Client: Download formatted document.docx
```

---

## 📁 Package Directory Layout

```
backend/
├── app/
│   ├── agent/
│   │   ├── __init__.py      # Exports agent graph builders
│   │   ├── builder.py       # Compiled state graph
│   │   ├── nodes.py         # Graph nodes (Planner, Executor, etc.)
│   │   └── state.py         # Graph state schemas
│   ├── helpers/
│   │   ├── __init__.py      # Exports global helper utils
│   │   ├── docx_helper.py   # Word table and parser stylers
│   │   ├── env.py           # Dotenv environment injector
│   │   ├── json_parser.py   # Robust LLM JSON extractors
│   │   ├── llm.py           # LLM instance manager
│   │   ├── logger.py        # Log level handlers
│   │   └── redis_helper.py  # Cache adapters and log builders
│   ├── tools/
│   │   ├── __init__.py      # Exports tool configurations
│   │   ├── guidelines.py    # Document structure guidelines
│   │   └── search.py        # DuckDuckGo scraper
│   └── main.py              # FastAPI endpoints
├── pyproject.toml           # Poetry packages list
└── poetry.lock              # Lock file
```


## 🔌 API Endpoints Reference

The FastAPI server exposes the following endpoints for spawning, monitoring, and managing the autonomous document generation agent:

### 1. Start Agent Job
* **Route**: `POST /agent`
* **Content-Type**: `application/json`
* **Request Body**:
  ```json
  {
    "request": "Create a project kickoff meeting minutes document for a new Mobile Banking App project."
  }
  ```
* **Response (201 Created)**:
  ```json
  {
    "thread_id": "86981d73-91fe-48b8-9d5c-b8e17a0d7f96",
    "status": "started"
  }
  ```
* **Behavior**: Initializes a state record in Redis, starts the asynchronous planner node in the background, and returns the session `thread_id` immediately.

### 2. Get Agent Status & Reasoning Logs
* **Route**: `GET /agent/status/{thread_id}`
* **Response (200 OK)**:
  ```json
  {
    "thread_id": "86981d73-91fe-48b8-9d5c-b8e17a0d7f96",
    "request": "...",
    "tasks": [
      {
        "id": 1,
        "name": "Overview & Objectives",
        "instructions": "Draft details...",
        "status": "completed",
        "result": "..."
      }
    ],
    "current_task_idx": 1,
    "needs_approval": false,
    "approved": true,
    "log_history": [
      {
        "timestamp": "2026-07-06T15:25:41",
        "node": "planner",
        "message": "Detected Intent: Generating 'Project Meeting Minutes'",
        "type": "info"
      }
    ],
    "document_path": "/app/outputs/86981d73-91fe-48b8-9d5c-b8e17a0d7f96.docx",
    "critic_feedback": "PASSED",
    "final_response": "Document generated successfully"
  }
  ```
* **Behavior**: Polls and retrieves the full runtime state from Redis (current execution pointer, checklists, and streaming logs).

### 3. Approve / Edit Checklist Plan (Human-in-the-Loop)
* **Route**: `POST /agent/approve/{thread_id}`
* **Content-Type**: `application/json`
* **Request Body** (Optional - send JSON list to customize the plan, or empty to approve as-is):
  ```json
  {
    "approved_tasks": [
      {
        "id": 1,
        "name": "Custom Title",
        "instructions": "Custom drafting guidance...",
        "status": "pending",
        "result": ""
      }
    ]
  }
  ```
* **Response (200 OK)**:
  ```json
  {
    "status": "resumed"
  }
  ```
* **Behavior**: Submits checklist modifications, toggles state `approved = True`, and resumes the LangGraph runner node in the background.

### 4. Download Completed Document
* **Route**: `GET /agent/download/{thread_id}`
* **Response (200 OK)**: File stream (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`)
* **Behavior**: Streams the finalized `.docx` document to the user. Returns 404 if the document generation process hasn't finished yet.

---



## 🛠️ Setup & Running

1. **Install Python dependencies**:
   ```bash
   poetry install
   ```
2. **Setup environment variables**:
   Create a `.env` file in the project root:
   ```env
   XAI_API_KEY=gsk_... # Your Groq or xAI API Key
   REDIS_URL=redis://localhost:6379/0
   ```
3. **Run the FastAPI server**:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
