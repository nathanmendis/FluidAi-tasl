import os
import json
import redis
from datetime import datetime
from . import env
from .logger import logger

def get_redis_client():
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")
    if "redis:6379" in redis_url and not os.path.exists("/.dockerenv"):
        redis_url = redis_url.replace("redis:6379", "127.0.0.1:6379")
    return redis.Redis.from_url(redis_url, decode_responses=True)

def load_state_from_redis(thread_id: str):
    r = get_redis_client()
    key = f"agent_state:{thread_id}"
    data = r.get(key)
    if data:
        return json.loads(data)
    return None

def save_state_to_redis(state):
    r = get_redis_client()
    key = f"agent_state:{state['thread_id']}"
    r.set(key, json.dumps(state))
    logger.info(f"Saved agent state to Redis: {key}")

def add_log(state, node: str, message: str, log_type: str = "info"):
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "node": node,
        "message": message,
        "type": log_type
    }
    if "log_history" not in state or state["log_history"] is None:
        state["log_history"] = []
    state["log_history"].append(log_entry)
    logger.info(f"[{node}] {message}")
