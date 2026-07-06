from langgraph.graph import StateGraph, END
from .state import AgentState
from .nodes import planner_node, executor_node, critic_node, doc_generator_node

def should_continue(state: AgentState):
    """Determine routing path based on current state."""
    # Check if human approval is pending
    if state.get("needs_approval"):
        return "human_approval"
        
    # Check tasks index
    if state["current_task_idx"] < len(state["tasks"]):
        return "executor"
        
    # If all tasks are completed, check critic feedback
    if not state.get("critic_feedback"):
        # Route to critic node (mapped via 'doc_generator' in executor conditional edge)
        return "doc_generator"
        
    if state.get("critic_feedback") == "PASSED":
        return "doc_generator"
        
    return "doc_generator"

def create_agent_graph():
    workflow = StateGraph(AgentState)
    
    # Register Nodes
    workflow.add_node("planner", planner_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("critic", critic_node)
    workflow.add_node("doc_generator", doc_generator_node)
    
    # Set Entry Point
    workflow.set_entry_point("planner")
    
    # Conditional Edges
    workflow.add_conditional_edges(
        "planner",
        should_continue,
        {
            "human_approval": END,
            "executor": "executor"
        }
    )
    
    workflow.add_conditional_edges(
        "executor",
        should_continue,
        {
            "executor": "executor",
            "doc_generator": "critic"
        }
    )
    
    workflow.add_conditional_edges(
        "critic",
        should_continue,
        {
            "executor": "executor",
            "doc_generator": "doc_generator"
        }
    )
    
    workflow.add_edge("doc_generator", END)
    
    return workflow.compile()
