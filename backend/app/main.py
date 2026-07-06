import os
import uuid
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, BackgroundTasks, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.helpers import load_state_from_redis, logger
from app.agent import (
    create_agent_graph, 
    AgentState, 
    add_log, 
    save_state_to_redis
)

app = FastAPI(title="Autonomous Document Generation Agent API")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic Schemas
class AgentRequest(BaseModel):
    request: str

class ApprovalRequest(BaseModel):
    approved_tasks: Optional[List[Dict[str, Any]]] = None

# Background Graph Runner
def run_agent_graph_background(thread_id: str):
    try:
        # Load state
        state = load_state_from_redis(thread_id)
        if not state:
            return
            
        graph = create_agent_graph()
        
        # Run graph
        final_state = graph.invoke(state)
        
        # Save final state
        save_state_to_redis(final_state)
    except Exception as e:
        state = load_state_from_redis(thread_id)
        if state:
            add_log(state, "system", f"Fatal background execution error: {str(e)}", "error")
            state["needs_approval"] = False
            save_state_to_redis(state)

@app.post("/agent", status_code=status.HTTP_201_CREATED)
def start_agent(payload: AgentRequest, background_tasks: BackgroundTasks):
    """Start a new autonomous document generation process."""
    thread_id = str(uuid.uuid4())
    
    # Initialize state
    initial_state: AgentState = {
        "thread_id": thread_id,
        "request": payload.request,
        "tasks": [],
        "current_task_idx": 0,
        "drafted_sections": {},
        "critic_feedback": "",
        "log_history": [],
        "document_path": "",
        "needs_approval": False,
        "approved": False,
        "retry_count": 0,
        "final_response": ""
    }
    
    add_log(initial_state, "system", f"Initialized agent run for request: '{payload.request}'", "info")
    save_state_to_redis(initial_state)
    
    # Run the graph in background
    background_tasks.add_task(run_agent_graph_background, thread_id)
    
    return {"thread_id": thread_id, "status": "started"}

@app.get("/agent/status/{thread_id}")
def get_agent_status(thread_id: str):
    """Retrieve the current state, task list, and log history of an agent thread."""
    state = load_state_from_redis(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail="Thread ID not found")
    return state

@app.post("/agent/approve/{thread_id}")
def approve_agent_plan(thread_id: str, payload: ApprovalRequest, background_tasks: BackgroundTasks):
    """Approve the generated task list/plan and resume execution."""
    state = load_state_from_redis(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail="Thread ID not found")
        
    if not state.get("needs_approval"):
        raise HTTPException(status_code=400, detail="This thread is not waiting for approval")
        
    # Update tasks if overridden
    if payload.approved_tasks:
        state["tasks"] = payload.approved_tasks
        add_log(state, "human_approval", "User updated and approved the execution plan.", "info")
    else:
        add_log(state, "human_approval", "User approved the proposed execution plan without changes.", "info")
        
    state["needs_approval"] = False
    state["approved"] = True
    save_state_to_redis(state)
    
    # Resume graph execution in the background
    background_tasks.add_task(run_agent_graph_background, thread_id)
    
    return {"status": "resumed"}

@app.get("/agent/download/{thread_id}")
def download_document(thread_id: str):
    """Download the completed Word document."""
    state = load_state_from_redis(thread_id)
    if not state:
        raise HTTPException(status_code=404, detail="Thread ID not found")
        
    doc_path = state.get("document_path")
    if not doc_path or not os.path.exists(doc_path):
        raise HTTPException(status_code=404, detail="Document not generated yet or file missing")
        
    return FileResponse(
        path=doc_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"generated_doc_{thread_id[:8]}.docx"
    )
