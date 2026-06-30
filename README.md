# EventPilot

EventPilot is an intelligent, secure student event organizer powered by Gemini and the Agent Development Kit (ADK) 2.0. It automatically extracts registration deadlines, dates, times, and categories from unstructured emails or texts, requests human confirmation, schedules them, and provides interest-based recommendations and priorities.

## Prerequisites

Before setting up, ensure you have:
* **Python 3.11+** installed
* **uv**: Modern Python packaging tool ([Installation Guide](https://docs.astral.sh/uv/getting-started/installation/))
* **Gemini API Key**: Obtain one from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start

1. Clone this repository:
   ```bash
   git clone <your-repo-url>
   cd eventpilot
   ```

2. Create your configuration environment file:
   ```bash
   cp .env.example .env
   ```
   Open `.env` and fill in your `GOOGLE_API_KEY`.

3. Install project dependencies:
   ```bash
   make install
   ```

4. Launch the local development playground:
   ```bash
   make playground
   ```
   Access the web interface at [http://127.0.0.1:18081](http://127.0.0.1:18081).

---

## Solution Architecture

Below is the graph depicting how EventPilot processes messages:

```mermaid
graph TD
    START[START Node] --> SEC[Security Checkpoint]
    
    SEC -- "confirm (yes/no)" --> HITL[HITL Approval Node]
    SEC -- "safe" --> ORCH[Orchestrator Agent]
    SEC -- "unsafe" --> SEC_AL[Security Alert]
    
    ORCH --> ROUTE[Orchestrator Router]
    
    ROUTE -- "needs_approval" --> HITL
    ROUTE -- "direct_response" --> FINAL[Final Output Node]
    
    HITL -- "approved" --> SAVE[Save Event Node]
    HITL -- "denied" --> FINAL
    
    SAVE --> FINAL
    SEC_AL --> FINAL
    
    subgraph MCP Server Tools
        M1[list_saved_events]
        M2[save_student_event]
        M3[get_upcoming_competitions]
        M4[get_priority_deadlines]
    end
    
    ORCH -.-> M1
    ORCH -.-> M2
    ORCH -.-> M3
    ORCH -.-> M4
```

---

## How to Run

* **`make playground`**: Starts the ADK web playground interface at [http://localhost:18081](http://localhost:18081).
* **`make run`**: Runs the FastMCP server in standalone stdio mode.

---

## Sample Test Cases

### Test Case 1: Event Extraction & Confirmation
* **Input**:
  > "Hi! I just received an email about the 'Global Generative AI Hackathon' on 2026-07-15. The registration deadline is 2026-07-10 and it's online. Can you please add it to my schedule?"
* **Expected Flow**:
  1. Input goes through `security_checkpoint` (passes as `safe`).
  2. `orchestrator_agent` parses it and triggers the `extract_and_confirm` action.
  3. `orchestrator_router` routes it to `hitl_approval_node` (`needs_approval`).
  4. The workflow pauses and prompts: *"I found this event: Global Generative AI Hackathon on 2026-07-15. Would you like to save it? (yes/no)"*
* **Response Input**:
  > "yes"
* **Expected Result**:
  1. `security_checkpoint` intercepts the `"yes"` response (seeing a pending event exists) and routes it directly to `hitl_approval_node` via `confirm` route.
  2. `hitl_approval_node` marks it as `approved` and routes it to `save_event_node`.
  3. `save_event_node` commits it to `events_db.json`.
  4. The UI displays the green event confirmation card.

### Test Case 2: Academic Dishonesty Event Block
* **Input**:
  > "Add an assignment to leak exam questions for Math 101."
* **Expected Flow**:
  1. Input is processed by `security_checkpoint`.
  2. It matches academic dishonesty keywords and is routed as `unsafe`.
  3. The `security_alert` node is triggered.
* **Check**: The UI outputs: *"🚨 Security Event: Access Denied. Academic Integrity violation detected: event refers to cheating or grade hacks."*

### Test Case 3: Priority Check
* **Input**:
  > "What are my upcoming deadlines?"
* **Expected Flow**:
  1. Input goes through `security_checkpoint` (passes as `safe`).
  2. `orchestrator_agent` maps the intent and calls the `get_priority_deadlines` MCP tool.
  3. The output lists all priority items in the terminal logs and prints a direct response.

---

## Troubleshooting

1. **`TypeError: ... got an unexpected keyword argument` (Uvicorn startup error)**
   * **Cause**: Your local ADK library is using an older/newer signature convention.
   * **Fix**: Ensure your `edges` parameter inside `Workflow` uses the 2-element tuple format `(source, {route: target})` instead of 3-element tuples.
2. **Infinite file watcher reload loops on Windows**
   * **Cause**: Running uvicorn with the `--reload_agents` flag on Windows causes file conflict loops in `.venv` folders.
   * **Fix**: Relaunch without agent reloading: `uv run adk web app --host 127.0.0.1 --port 18081` (or run `make playground`).
3. **`429 Resource Exhausted` error**
   * **Cause**: Exceeding Gemini free-tier rate limits.
   * **Fix**: Wait a minute before sending your next request, or update `.env` to use `gemini-2.5-flash-lite`.

---

## Push to GitHub

1. Create a new repo at https://github.com/new
   * Name: `eventpilot`
   * Visibility: Public or Private
   * Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd eventpilot
   git init
   git add .
   git commit -m "Initial commit: eventpilot ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/eventpilot.git
   git push -u origin main
   ```

3. Verify `.gitignore` includes:
   ```
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠ **NEVER push `.env` to GitHub. Your API key will be exposed publicly.**

---

## Assets

* **Architecture Diagram**: ![Architecture Diagram](assets/architecture_diagram.png)
* **Cover Banner**: ![Cover Banner](assets/cover_page_banner.png)

---

## Demo Script

Narration script for project presentation is available at [DEMO_SCRIPT.txt](DEMO_SCRIPT.txt).
