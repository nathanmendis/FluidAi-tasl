from typing import Dict, List, Any, TypedDict

class AgentState(TypedDict):
    thread_id: str
    request: str
    tasks: List[Dict[str, Any]]
    current_task_idx: int
    drafted_sections: Dict[str, str]
    critic_feedback: str
    log_history: List[Dict[str, Any]]
    document_path: str
    needs_approval: bool
    approved: bool
    retry_count: int
    final_response: str
