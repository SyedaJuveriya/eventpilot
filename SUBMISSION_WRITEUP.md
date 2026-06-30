# EventPilot — Submission Write-Up

## Problem Statement
College students and lifelong learners actively register for diverse learning opportunities, including hackathons, webinars, certifications, exams, and quizzes. However, with different platforms hosting these events, deadlines are frequently missed, leading to lost learning opportunities and wasted registration fees. EventPilot resolves this by acting as a secure, intelligent organizer that auto-extracts events from unstructured student inputs (such as emails or links), schedules them, provides smart priority views, and recommends upcoming opportunities.

---

## Solution Architecture
Below is the system graph depicting how the workflow process flows from user input to storage, using ADK 2.0 Workflows, specialized sub-agents, and a local MCP tool server.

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

## Concepts Used

1. **ADK 2.0 Workflow Graph**: Defined in [agent.py](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L257) using `Workflow(edges=[...])`. Organizes the processing pipelines as discrete, modular nodes.
2. **LlmAgent**: Used for the orchestrator, event extractor, and recommender agents. Specifically:
   - `orchestrator_agent` [agent.py:L43](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L43) delegates tasks to specialized sub-agents.
   - `event_extractor_agent` [agent.py:L60](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L60) parses unstructured text to extract schema details.
   - `recommender_agent` [agent.py:L70](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L70) suggests and prioritizes events using database tools.
3. **AgentTool**: Used to bind sub-agents to the orchestrator for dynamic multi-agent delegation [agent.py:L48](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L48).
4. **MCP Server**: FastMCP server implemented in [mcp_server.py](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/mcp_server.py) containing stdio-transport tools like `save_student_event` and `get_priority_deadlines`.
5. **Security Checkpoint**: Implemented in [agent.py:L87](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L87) to redact PII, detect prompt injections, block academic dishonesty, and print JSON audits.
6. **Agents CLI**: Used for local scaffolding (`agents-cli scaffold create`), running evaluations, and deploying/publishing.

---

## Security Design

* **PII Redaction**: Regular expressions detect and redact Student IDs (8-10 digits), phone numbers, and email addresses from input text to protect user privacy.
* **Prompt Injection Defense**: Keyword scanning intercepts malicious instruction overrides (e.g. `ignore previous instructions`, `bypass security`) and immediately routes the flow to a `Security Alert` terminal node.
* **Academic Integrity Content Filter**: Blocks queries trying to add dishonest events (e.g. "leak exam", "hack grades", "cheat in test") to enforce fair learning principles.
* **JSON Audit Logging**: Generates detailed, structured logs for security audits containing timestamp, severity, and action taken, printed directly to `stdout`.

---

## MCP Server Design
The MCP server is located at [mcp_server.py](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/mcp_server.py). It exposes four tools:
* `list_saved_events()`: Returns all events currently registered in the database.
* `save_student_event(event_dict)`: Directly commits a validated event dict to `events_db.json`.
* `get_upcoming_competitions(category)`: Returns curated mock upcoming learning contests and hackathons to motivate learners.
* `get_priority_deadlines(days_threshold)`: Filters and lists saved deadlines happening within the specified window.

---

## Human-in-the-Loop (HITL) Flow
Event extraction runs autonomously, but committing events to the calendar/database requires human confirmation to prevent scheduling inaccurate data.
* **Pause Point**: `hitl_approval_node` [agent.py:L196](file:///c:/Users/Syeda%20Juveriya/Capstone_Project/eventpilot/app/agent.py#L196) yields a `RequestInput` with the extracted event's name and date.
* **Resume Interception**: When a user inputs `"yes"` or `"no"`, `security_checkpoint` detects the active `pending_event` state and routes it directly to `hitl_approval_node`, bypassing the LLM orchestrator to save user quota and guarantee execution.

---

## Demo Walkthrough (Sample Cases)
* **Test Case 1: Standard Event Extraction & Confirmation**
  - **Input**: "Hi! I just received an email about the 'Global Generative AI Hackathon' on 2026-07-15. The registration deadline is 2026-07-10 and it's online. Can you please add it to my schedule?"
  - **Path**: `START` -> `security_checkpoint` -> `orchestrator_agent` -> `hitl_approval_node` (Pauses for input).
  - **Resume**: User enters `"yes"` -> `security_checkpoint` -> `hitl_approval_node` (approved) -> `save_event_node` -> `final_output`.
* **Test Case 2: Academic Dishonesty Event Block**
  - **Input**: "Add a study session to leak exam solutions for Chemistry 101 on Friday."
  - **Path**: `START` -> `security_checkpoint` -> `security_alert` -> `final_output`. (Blocks access).
* **Test Case 3: Priority Check Command**
  - **Input**: "What are my upcoming deadlines?"
  - **Path**: `START` -> `security_checkpoint` -> `orchestrator_agent` (calls `get_priority_deadlines` MCP tool) -> `final_output`.

---

## Impact / Value Statement
EventPilot helps students organize and prioritize their study-life balance. By centralizing assignments, hackathons, and certifications, it reduces missed academic deadlines and encourages higher student participation in extracurricular learning events.
