import json
from langchain_core.tools import tool

@tool
def get_document_formatting_guidelines(doc_type: str) -> str:
    """Get the standard structure and document formatting guidelines for different types of documents (e.g., meeting_minutes, product_spec, proposal)."""
    doc_type_lower = doc_type.lower()
    if "minutes" in doc_type_lower or "kickoff" in doc_type_lower:
        return json.dumps({
            "title": "Project Kickoff Meeting Minutes",
            "sections": [
                "Header Info (Project Name, Date, Time, Location, Facilitator)",
                "Meeting Objective",
                "Attendees & Key Stakeholders",
                "Discussion Summary (Core Modules, Architecture, Security, UI/UX)",
                "Decisions Made",
                "Action Items Table (Task, Owner, Deadline)",
                "Next Meeting & Adjournment"
            ]
        }, indent=2)
    elif "spec" in doc_type_lower or "prd" in doc_type_lower:
        return json.dumps({
            "title": "Product Specification Document (PRD)",
            "sections": [
                "Document Control (Version, Date, Authors)",
                "Executive Summary & Business Value",
                "User Personas & Use Cases",
                "Functional Requirements (with priorities)",
                "Non-Functional Requirements (Security, Performance, Safety)",
                "Proposed Architecture & Data Flow",
                "Key Metrics & Success Criteria",
                "Open Questions & Risks"
            ]
        }, indent=2)
    else:
        return json.dumps({
            "title": "Professional Business Document",
            "sections": [
                "Title Page / Header",
                "Executive Summary",
                "Background / Context",
                "Proposed Solution / Analysis",
                "Implementation Plan",
                "Conclusion & Recommendations"
            ]
        }, indent=2)
