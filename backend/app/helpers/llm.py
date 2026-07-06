import os
from langchain_openai import ChatOpenAI
from .logger import logger

def get_llm():
    api_key = os.getenv("XAI_API_KEY", "")
    
    # Auto-detect Groq key
    if api_key.startswith("gsk_"):
        api_base = "https://api.groq.com/openai/v1"
        model_name = os.getenv("MODEL_NAME")
        if not model_name or "grok" in model_name:
            model_name = "llama-3.3-70b-versatile"
        logger.info(f"Groq API key detected. Using model: {model_name} at base: {api_base}")
    else:
        api_base = os.getenv("XAI_API_BASE", "https://api.x.ai/v1")
        model_name = os.getenv("MODEL_NAME", "grok-beta")
        logger.info(f"xAI API key detected. Using model: {model_name} at base: {api_base}")
    
    if not api_key:
        logger.warning("XAI_API_KEY not found in environment. Falling back to dummy credentials.")
    
    return ChatOpenAI(
        model=model_name,
        openai_api_key=api_key,
        openai_api_base=api_base,
        temperature=0.1
    )
