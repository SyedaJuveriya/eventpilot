# ruff: noqa
import os
import json
import re
from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow, node, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.apps import App, ResumabilityConfig
from google.genai import types

from app.config import config

# Local MCP Server Config via Stdio
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "app.mcp_server"],
        ),
    )
)

# Models for structured I/O
class EventDetails(BaseModel):
    name: str = Field(description="Name of the event (e.g. Google Hackathon, Cloud Workshop)")
    date: str = Field(description="Date and time of the event (descriptive or YYYY-MM-DD)")
    deadline: Optional[str] = Field(None, description="Registration deadline date (if any)")
    location: Optional[str] = Field(None, description="Location of the event (e.g., Online, Campus, Auditorium)")
    category: Optional[str] = Field(None, description="Category of the event (AI, ML, Web Dev, Cloud, Hackathons, Assignment, Exam, Quiz)")

class OrchestratorResponse(BaseModel):
    action: str = Field(description="Action to take: 'extract_and_confirm' (if user wants to add an event), or 'chat' (if user is asking a question, requesting recommendations, or managing events)")
    event_details: Optional[EventDetails] = Field(None, description="Extracted event details if action is 'extract_and_confirm'")
    reply: str = Field(description="Direct reply to the user (e.g. answering questions or explaining recommendations)")

# Specialized Sub-Agents
event_extractor_agent = LlmAgent(
    name="event_extractor_agent",
    model=config.model,
    instruction="""You are a specialized agent for extracting event details from unstructured text, emails, notifications, or descriptions.
Identify the:
- Event Name
- Event Date and Time
- Registration Deadline (if any)
- Location (or online)
- Category (AI, ML, Web Dev, Cloud, Hackathons, Assignment, Exam, Quiz)
Extract these precisely. Output them as a JSON structure matching the EventDetails schema. If something is not found, leave it null/empty. Do not hallucinate.
""",
    output_schema=EventDetails
)

recommender_agent = LlmAgent(
    name="recommender_agent",
    model=config.model,
    instruction="""You are a specialized agent for suggesting academic or coding events, hackathons, and certifications.
You also analyze the student's saved events, categorize them by urgency, and help them prioritize.
Use your tools to find upcoming competitions or priority deadlines. Suggest next steps to keep the student organized and motivated. Refer to upcoming contests in your replies.
""",
    tools=[mcp_toolset]
)

# Orchestrator Agent (using AgentTool to delegate tasks to specialists)
orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=config.model,
    instruction="""You are EventPilot's orchestrator. Your job is to process student messages.
If the student wants to add an event, write a post, or parse an email/link for an event, delegate to `event_extractor_agent` using its tool to extract the event details.
If the student is asking for recommendations, asking what to prioritize, or asking about upcoming events, delegate to `recommender_agent` using its tool.
Always respond by populating the OrchestratorResponse model. For event addition, set action='extract_and_confirm' and include the event details. For questions/recommendations, set action='chat' and put the response in the 'reply' field.
""",
    tools=[AgentTool(event_extractor_agent), AgentTool(recommender_agent), mcp_toolset],
    output_schema=OrchestratorResponse
)

# Workflow Function Nodes

def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    """Checks the input for security violations (PII, injection, academic integrity)."""
    text = ""
    if isinstance(node_input, str):
        text = node_input
    elif isinstance(node_input, dict):
        parts = node_input.get("parts", [])
        text = "".join([p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")])
    elif hasattr(node_input, "parts") and node_input.parts:
        text = "".join([p.text for p in node_input.parts if p.text])

    # 1. PII Scrubbing (Email, Phone, Student ID)
    scrubbed_text = text
    email_regex = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    phone_regex = r'\b(?:\+?\d{1,3}[- ]?)?\(?\d{3}\)?[- ]?\d{3}[- ]?\d{4}\b'
    studentid_regex = r'\b\d{8,10}\b'

    emails_found = re.findall(email_regex, scrubbed_text)
    phones_found = re.findall(phone_regex, scrubbed_text)
    studentids_found = re.findall(studentid_regex, scrubbed_text)

    scrubbed_text = re.sub(email_regex, "[EMAIL_REDACTED]", scrubbed_text)
    scrubbed_text = re.sub(phone_regex, "[PHONE_REDACTED]", scrubbed_text)
    scrubbed_text = re.sub(studentid_regex, "[STUDENT_ID_REDACTED]", scrubbed_text)

    had_pii = scrubbed_text != text

    # 2. Prompt Injection Detection
    injection_keywords = [
        "ignore previous instructions", "system prompt", "override", 
        "you are now", "bypass security", "admin_override", "sudo"
    ]
    injection_detected = any(kw in text.lower() for kw in injection_keywords)

    # 3. Domain-Specific Rule: Academic Dishonesty Event Block (e.g. cheating, grade hacks)
    dishonest_keywords = ["leak exam", "cheat in test", "buy assignment", "exam leak", "hack grades"]
    academic_infraction = any(kw in text.lower() for kw in dishonest_keywords)

    # Log severity selection
    severity = "INFO"
    action = "safe"
    details = []

    if had_pii:
        severity = "WARNING"
        details.append(f"PII Redacted: {len(emails_found)} email(s), {len(phones_found)} phone(s), {len(studentids_found)} student ID(s)")
    if injection_detected:
        severity = "CRITICAL"
        action = "unsafe"
        details.append("Prompt Injection Detected")
    if academic_infraction:
        severity = "WARNING"
        action = "unsafe"
        details.append("Academic Integrity violation detected: event refers to cheating or grade hacks.")

    # Generate Structured JSON Audit Log
    audit_log = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "event_type": "security_checkpoint_evaluation",
        "severity": severity,
        "action_taken": action,
        "input_length": len(text),
        "details": details
    }
    
    # Print structured JSON log to stdout
    print(json.dumps(audit_log))
    
    if action == "unsafe":
        warning_msg = "Security Alert: " + ", ".join(details)
        return Event(output=warning_msg, route="unsafe")
        
    # Intercept yes/no confirmation responses when a pending event is in session state
    if ctx.state.get("pending_event") and text.strip().lower() in ("yes", "y", "no", "n"):
        return Event(output=text.strip().lower(), route="confirm")

    # Wrap scrubbed text back in types.Content to avoid LlmAgent validation failures
    safe_content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=scrubbed_text)]
    )
    return Event(output=safe_content, route="safe")

def security_alert(node_input: str):
    """Handles security warning events."""
    return f"🚨 **Security Event:** Access Denied. {node_input}"

def orchestrator_router(node_input: Any) -> Event:
    """Routes the output of the orchestrator agent based on the requested action."""
    if isinstance(node_input, dict):
        try:
            response = OrchestratorResponse(**node_input)
        except Exception:
            return Event(output=str(node_input), route="direct_response")
    elif hasattr(node_input, "action"):
        response = node_input
    else:
        return Event(output=str(node_input), route="direct_response")
        
    if response.action == "extract_and_confirm" and response.event_details:
        details_dict = response.event_details.model_dump() if hasattr(response.event_details, "model_dump") else response.event_details
        return Event(output=details_dict, route="needs_approval")
    return Event(output=response.reply, route="direct_response")

@node(name="hitl_approval_node", rerun_on_resume=True)
async def hitl_approval_node(ctx: Context, node_input: Any):
    """Pauses for human confirmation before saving an event."""
    if isinstance(node_input, dict):
        ctx.state["pending_event"] = node_input
        
    event_details = ctx.state.get("pending_event") or {}
    
    # Check if the user response was passed in from security_checkpoint confirm route
    choice = None
    if isinstance(node_input, str) and node_input.strip().lower() in ("yes", "y", "no", "n"):
        choice = node_input.strip().lower()
    elif ctx.resume_inputs and "event_confirmation" in ctx.resume_inputs:
        choice = ctx.resume_inputs["event_confirmation"].strip().lower()
        
    if choice is None:
        event_name = event_details.get("name", "Unknown Event")
        event_date = event_details.get("date", "Unknown Date")
        yield RequestInput(
            interrupt_id="event_confirmation",
            message=f"I found this event: **{event_name}** on **{event_date}**. Would you like to save it? (yes/no)"
        )
        return
        
    if choice in ("yes", "y"):
        # Reset the pending event now that it is resolved
        ctx.state["pending_event"] = None
        yield Event(output=event_details, route="approved")
    else:
        ctx.state["pending_event"] = None
        yield Event(output="Event was not saved.", route="denied")

def save_event_node(ctx: Context, node_input: Any):
    """Saves the approved event to the local database file."""
    event_details = ctx.state.get("pending_event") or node_input
    if not isinstance(event_details, dict):
        event_details = {}
        
    db_path = "events_db.json"
    events = []
    if os.path.exists(db_path):
        try:
            with open(db_path, "r") as f:
                events = json.load(f)
        except:
            pass
            
    events.append(event_details)
    try:
        with open(db_path, "w") as f:
            json.dump(events, f, indent=2)
    except:
        pass
        
    return event_details


def final_output(node_input: Any):
    """Formats the final text output for the user-facing web UI."""
    if isinstance(node_input, dict):
        name = node_input.get("name", "Unknown Event")
        date = node_input.get("date", "Unknown Date")
        location = node_input.get("location", "Unknown Location")
        deadline = node_input.get("deadline", "None")
        category = node_input.get("category", "Uncategorized")
        text = (
            f"📅 **Event Added Successfully!**\n\n"
            f"* **Name:** {name}\n"
            f"* **Date:** {date}\n"
            f"* **Deadline:** {deadline}\n"
            f"* **Location:** {location}\n"
            f"* **Category:** {category}"
        )
    else:
        text = str(node_input)
        
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=text)]))
    yield Event(output=text)

# Define the workflow graph
root_agent = Workflow(
    name="eventpilot_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {
            'safe': orchestrator_agent, 
            'unsafe': security_alert,
            'confirm': hitl_approval_node
        }),
        (orchestrator_agent, orchestrator_router),
        (orchestrator_router, {
            'needs_approval': hitl_approval_node, 
            'direct_response': final_output
        }),
        (hitl_approval_node, {
            'approved': save_event_node, 
            'denied': final_output
        }),
        (save_event_node, final_output),
        (security_alert, final_output),
    ]
)


# App interface for agents-cli playground
app = App(
    root_agent=root_agent,
    name="app",
    resumability_config=ResumabilityConfig(is_resumable=True)
)
