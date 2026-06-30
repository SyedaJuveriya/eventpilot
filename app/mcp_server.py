from mcp.server.fastmcp import FastMCP
import json
import os
from datetime import datetime

# Initialize FastMCP
mcp = FastMCP("EventPilot MCP Server")

DB_PATH = "events_db.json"

def _load_db():
    if not os.path.exists(DB_PATH):
        return []
    try:
        with open(DB_PATH, "r") as f:
            return json.load(f)
    except:
        return []

def _save_db(data):
    with open(DB_PATH, "w") as f:
        json.dump(data, f, indent=2)

@mcp.tool()
def list_saved_events() -> str:
    """List all student events currently saved in the local database."""
    events = _load_db()
    if not events:
        return "No events currently scheduled."
    return json.dumps(events, indent=2)

@mcp.tool()
def save_student_event(name: str, date: str, deadline: str = None, location: str = None, category: str = None) -> str:
    """Save a new student event to the local database."""
    events = _load_db()
    new_event = {
        "name": name,
        "date": date,
        "deadline": deadline,
        "location": location,
        "category": category,
        "created_at": datetime.now().isoformat()
    }
    events.append(new_event)
    _save_db(events)
    return f"Successfully saved event: {name}"

@mcp.tool()
def get_upcoming_competitions(category_filter: str = None) -> str:
    """Get a list of mock upcoming competitions, hackathons, and certifications in AI, ML, Web Dev, Cloud, and Coding."""
    opportunities = [
        {"name": "Global Generative AI Hackathon", "date": "2026-07-15", "deadline": "2026-07-10", "category": "AI", "location": "Online"},
        {"name": "Google Cloud Career Certification Prep", "date": "2026-07-22", "deadline": "2026-07-20", "category": "Cloud", "location": "Online Workshop"},
        {"name": "Data Science & ML Coding Contest", "date": "2026-08-05", "deadline": "2026-08-01", "category": "ML", "location": "University Auditorium"},
        {"name": "Web3 & React Developer Challenge", "date": "2026-07-28", "deadline": "2026-07-25", "category": "Web Dev", "location": "Online"},
        {"name": "AWS Serverless Workshop", "date": "2026-08-12", "deadline": "2026-08-10", "category": "Cloud", "location": "Online"},
    ]
    if category_filter:
        filtered = [o for o in opportunities if category_filter.lower() in o["category"].lower()]
        return json.dumps(filtered, indent=2)
    return json.dumps(opportunities, indent=2)

@mcp.tool()
def get_priority_deadlines() -> str:
    """Get a dashboard categorization of saved events into 'Today', 'This Week', and 'Upcoming'."""
    events = _load_db()
    if not events:
        return "No events in database. Priority dashboard is empty."
    
    # Simple relative date categorization
    now = datetime.now()
    
    dashboard = {"Today": [], "This Week": [], "Upcoming": []}
    
    for event in events:
        try:
            # Parse event date (handling simple YYYY-MM-DD or full ISO)
            evt_date_str = event["date"].split("T")[0]
            evt_date = datetime.strptime(evt_date_str, "%Y-%m-%d")
            delta = (evt_date - now).days
            
            if delta < 0:
                dashboard["Today"].append(event)
            elif delta == 0:
                dashboard["Today"].append(event)
            elif delta <= 7:
                dashboard["This Week"].append(event)
            else:
                dashboard["Upcoming"].append(event)
        except Exception:
            dashboard["Upcoming"].append(event)
            
    return json.dumps(dashboard, indent=2)

if __name__ == "__main__":
    mcp.run()
