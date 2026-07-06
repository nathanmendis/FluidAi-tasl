import os
import json
from datetime import datetime
from typing import Dict, List, Any

import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from langchain_core.prompts import ChatPromptTemplate

from app.helpers import (
    logger, 
    parse_json_safely, 
    get_llm, 
    save_state_to_redis, 
    add_log, 
    add_markdown_paragraph,
    add_markdown_table
)
from app.tools import web_search, get_document_formatting_guidelines
from .state import AgentState

# --- GRAPH NODES ---

def planner_node(state: AgentState) -> AgentState:
    """Analyze request, find document structure, and create a checklist of tasks."""
    if state.get("approved") and state.get("tasks"):
        add_log(state, "planner", "Plan already approved. Resuming execution and proceeding to tasks...", "info")
        return state
        
    add_log(state, "planner", "Analyzing request and determining plan...", "info")
    
    llm = get_llm()
    
    # Intent detection
    intent = "General Business Document"
    req_lower = state["request"].lower()
    if "minutes" in req_lower or "kickoff" in req_lower:
        intent = "Project Meeting Minutes"
    elif "spec" in req_lower or "prd" in req_lower:
        intent = "Product Specification (PRD)"
    elif "proposal" in req_lower:
        intent = "Business Proposal"
    add_log(state, "planner", f"Detected Intent: Generating '{intent}'", "info")
    
    add_log(state, "planner", f"Tool 'get_document_formatting_guidelines' selected to retrieve standard structures for '{intent}'", "tool_call")
    guidelines_info = get_document_formatting_guidelines.invoke(state["request"])
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an expert autonomous planner AI. Analyze the user request and standard guidelines, then output a list of task steps required to generate the requested professional document. "
                   "Output ONLY a raw JSON list of tasks, where each task has keys: 'id' (int), 'name' (string description of section to research/draft), 'instructions' (string detailing what to write in this section). "
                   "CRITICAL: Do NOT assume or invent any missing facts, dates, names, or addresses not present in the user request. "
                   "If crucial information (like specific meeting location, times, or company names) is missing, write instructions for that task asking to leave a placeholder or query the user, "
                   "or prompt the user for input. Focus strictly on facts provided. "
                   "To minimize API usage and keep execution fast, limit the plan to EXACTLY 3 or 4 comprehensive sections. "
                   "Example structure: [{{'id': 1, 'name': 'Overview & Objectives', 'instructions': '...'}}]."),
        ("user", "User Request: {request}\n\nDocument structure guidelines:\n{guidelines}")
    ])
    
    chain = prompt | llm
    try:
        response = chain.invoke({"request": state["request"], "guidelines": guidelines_info})
        content = response.content.strip()
        tasks_list = parse_json_safely(content)
        
        state["tasks"] = [{"id": t["id"], "name": t["name"], "instructions": t["instructions"], "status": "pending", "result": ""} for t in tasks_list]
        state["current_task_idx"] = 0
        state["needs_approval"] = True  # Pause for human approval
        
        add_log(state, "planner", f"Graph Checkpoint: Proposed plan with {len(state['tasks'])} tasks is ready. Paused for human approval.", "info")
    except Exception as e:
        add_log(state, "planner", f"Failed to parse planner output: {str(e)}. Using fallback plan.", "error")
        # Fallback plan
        state["tasks"] = [
            {"id": 1, "name": "Overview & Executive Summary", "instructions": "Write a high level summary.", "status": "pending", "result": ""},
            {"id": 2, "name": "Detailed Content Section", "instructions": "Draft detailed content.", "status": "pending", "result": ""},
            {"id": 3, "name": "Next Steps & Timeline", "instructions": "Outline action items.", "status": "pending", "result": ""}
        ]
        state["current_task_idx"] = 0
        state["needs_approval"] = True
        
    save_state_to_redis(state)
    return state

def executor_node(state: AgentState) -> AgentState:
    """Execute the current task using reasoning and drafting tools."""
    tasks = state["tasks"]
    idx = state["current_task_idx"]
    
    if idx >= len(tasks):
        add_log(state, "agent_executor", "All tasks completed. Moving to critique phase.", "info")
        save_state_to_redis(state)
        return state
        
    task = tasks[idx]
    add_log(state, "agent_executor", f"Graph Checkpoint: Executing task {task['id']}/{len(tasks)}: '{task['name']}'", "info")
    
    # 1. Reasoning Search step
    add_log(state, "agent_executor", f"Tool 'web_search' selected for query: '{task['name']}'", "tool_call")
    search_context = web_search.invoke(task["name"] + " " + task["instructions"])
    add_log(state, "agent_executor", f"Retrieved search context context (length: {len(search_context)} characters)", "tool_output")
    
    # 2. Section drafting step
    llm = get_llm()
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an expert technical writer. Write a comprehensive, highly detailed professional section for a business document. "
                   "Incorporate the research context and follow instructions carefully. "
                   "CRITICAL: Do NOT assume, invent, or make up any names, dates, addresses, meeting times, locations, or specific metrics not provided in the user request. "
                   "If details (like a meeting address, time, or specific attendees) are missing, write a clean note stating that these details are pending confirmation "
                   "(e.g., 'Location: [Pending confirmation]'). Do NOT write generic dummy addresses like '123 Main Street' or make up attendee names. "
                   "Use Markdown formatting (headings, lists, tables where appropriate)."),
        ("user", "Section Name: {name}\nInstructions: {instructions}\n\nSearch Context:\n{context}")
    ])
    
    chain = prompt | llm
    try:
        response = chain.invoke({
            "name": task["name"],
            "instructions": task["instructions"],
            "context": search_context
        })
        draft = response.content.strip()
        state["drafted_sections"][task["name"]] = draft
        task["status"] = "completed"
        task["result"] = draft[:200] + "..."
        add_log(state, "agent_executor", f"Completed drafting Section '{task['name']}' ({len(draft)} characters generated)", "info")
    except Exception as e:
        add_log(state, "agent_executor", f"Error drafting section {task['name']}: {str(e)}", "error")
        state["drafted_sections"][task["name"]] = f"Drafting failed: {str(e)}"
        task["status"] = "failed"
        
    state["current_task_idx"] += 1
    save_state_to_redis(state)
    return state

def critic_node(state: AgentState) -> AgentState:
    """Reflect and self-check the entire document contents."""
    add_log(state, "critic", "Starting document self-check reflection...", "info")
    
    llm = get_llm()
    doc_draft = "\n\n".join([f"# {name}\n{text}" for name, text in state["drafted_sections"].items()])
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a demanding Editor-in-Chief. Review the drafted document against the original request. "
                   "Check for completeness, clarity, formatting, and make sure there are NO placeholders (e.g. '[Insert name here]'). "
                   "If it is high quality and ready, output ONLY 'PASSED'. "
                   "If it needs edits, output 'REJECTED' followed by clear, actionable feedback on what needs to be rewritten or expanded."),
        ("user", "Original User Request: {request}\n\nDrafted Document:\n{document}")
    ])
    
    chain = prompt | llm
    try:
        response = chain.invoke({"request": state["request"], "document": doc_draft})
        feedback = response.content.strip()
        
        if "PASSED" in feedback.upper() or feedback == "PASSED":
            state["critic_feedback"] = "PASSED"
            state["retry_count"] = 0
            add_log(state, "critic", "Self-check reflection PASSED. Drafted content meets formatting & quality criteria.", "info")
        else:
            state["critic_feedback"] = feedback
            state["retry_count"] += 1
            add_log(state, "critic", f"Self-check reflection REJECTED. Found issues: {feedback[:150]}...", "warning")
            
            # Perform a single-pass revision
            refine_prompt = ChatPromptTemplate.from_messages([
                ("system", "You are an expert editor. Rewrite the following document sections to address the critique feedback. "
                           "Ensure all placeholder names, brackets, or placeholder text are replaced with actual realistic information, dates are consistent, and formatting is optimized. "
                           "Output the corrected document. Format each section clearly, starting with the section name as a markdown header (e.g., '# Header Info')."),
                ("user", "Critique Feedback:\n{feedback}\n\nOriginal Draft:\n{document}")
            ])
            
            refine_chain = refine_prompt | llm
            refine_response = refine_chain.invoke({"feedback": feedback, "document": doc_draft})
            refined_content = refine_response.content.strip()
            
            # Parse the refined content back into state["drafted_sections"]
            sections = refined_content.split("\n# ")
            new_sections = {}
            for sec in sections:
                sec = sec.strip()
                if not sec:
                    continue
                if sec.startswith("# "):
                    sec = sec[2:]
                lines = sec.split("\n", 1)
                title = lines[0].strip()
                body = lines[1].strip() if len(lines) > 1 else ""
                new_sections[title] = body
                
            if new_sections:
                state["drafted_sections"] = new_sections
                add_log(state, "critic", "In-place single-pass revision applied successfully.", "info")
            else:
                state["drafted_sections"] = {"Final Polished Content": refined_content}
                add_log(state, "critic", "In-place revision applied as single text block.", "info")
            
            state["critic_feedback"] = "PASSED"
            
    except Exception as e:
        add_log(state, "critic", f"Error during reflection node: {str(e)}", "error")
        state["critic_feedback"] = "PASSED" # Fallback to avoid loop
        
    save_state_to_redis(state)
    return state

def doc_generator_node(state: AgentState) -> AgentState:
    """Compile the finalized drafts into a beautifully formatted .docx file using python-docx."""
    add_log(state, "doc_generator", "Graph Checkpoint: Generating professional Word document...", "info")
    
    doc = docx.Document()
    
    # Page Margins
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        
    # Styling Normal Style
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(12)
    font.color.rgb = RGBColor(0, 0, 0)
    
    # Title extraction and cleaning
    raw_title = state["request"]
    cleaned_title = raw_title
    for prefix in ["create a ", "write a ", "generate a ", "please create a ", "please write a ", "please generate a "]:
        if cleaned_title.lower().startswith(prefix):
            cleaned_title = cleaned_title[len(prefix):]
            break
    if "." in cleaned_title:
        cleaned_title = cleaned_title.split(".")[0]
    cleaned_title = cleaned_title.strip().title()
    
    # Title styling
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(36)
    title_p.paragraph_format.space_after = Pt(12)
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_p.add_run(cleaned_title)
    title_run.font.size = Pt(20)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(0, 0, 0)
    
    # Metadata Cover Page
    meta_p = doc.add_paragraph()
    meta_p.paragraph_format.space_after = Pt(24)
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta_p.add_run(f"Generated Autonomously by FluidAI Agent\nDate: {datetime.now().strftime('%Y-%m-%d')}\n")
    meta_run.font.size = Pt(10)
    meta_run.font.color.rgb = RGBColor(0, 0, 0)
    
    doc.add_page_break()
    
    # Add each section to document
    for name, content in state["drafted_sections"].items():
        clean_name = name.lstrip("# ").strip()
        
        # Section Header (Heading 1)
        h = doc.add_heading(level=1)
        h.paragraph_format.space_before = Pt(18)
        h.paragraph_format.space_after = Pt(6)
        h.paragraph_format.keep_with_next = True
        
        h_run = h.add_run(clean_name)
        h_run.font.size = Pt(16) # Main heading size
        h_run.font.bold = True
        h_run.font.color.rgb = RGBColor(0, 0, 0)
        
        # Parse content line-by-line for robust structural detection
        lines = content.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                i += 1
                continue
                
            # Detect Markdown Table
            if line.startswith("|") and i + 1 < len(lines) and lines[i+1].strip().startswith("|"):
                table_lines = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    table_lines.append(lines[i].strip())
                    i += 1
                add_markdown_table(doc, table_lines)
                continue
                
            # Check for list items
            if line.startswith("- ") or line.startswith("* "):
                line_clean = line.lstrip("-* ").strip()
                add_markdown_paragraph(doc, line_clean, style='List Bullet')
            # Check for lower level headers in text
            elif line.startswith("### "):
                clean_h3 = line.lstrip("# ").strip()
                h3 = doc.add_heading(level=3)
                h3.paragraph_format.space_before = Pt(8)
                h3.paragraph_format.space_after = Pt(3)
                h3.paragraph_format.keep_with_next = True
                h3_run = h3.add_run(clean_h3)
                h3_run.font.size = Pt(13)
                h3_run.font.bold = True
                h3_run.font.color.rgb = RGBColor(0, 0, 0)
            elif line.startswith("## "):
                clean_h2 = line.lstrip("# ").strip()
                h2 = doc.add_heading(level=2)
                h2.paragraph_format.space_before = Pt(12)
                h2.paragraph_format.space_after = Pt(4)
                h2.paragraph_format.keep_with_next = True
                h2_run = h2.add_run(clean_h2)
                h2_run.font.size = Pt(15) # Sub heading size
                h2_run.font.bold = True
                h2_run.font.color.rgb = RGBColor(0, 0, 0)
            else:
                add_markdown_paragraph(doc, line)
            i += 1
                    
    # Save the output file
    os.makedirs("/app/outputs", exist_ok=True)
    filename = f"/app/outputs/{state['thread_id']}.docx"
    doc.save(filename)
    
    state["document_path"] = filename
    state["final_response"] = f"Document generated successfully at {filename}"
    add_log(state, "doc_generator", f"Document generated and saved to {filename}", "info")
    
    save_state_to_redis(state)
    return state
