import os
from .logger import logger

def load_env_file():
    possible_paths = [
        ".env",
        "../.env",
        "../../.env",
        os.path.join(os.path.dirname(__file__), "..", "..", ".env"),
        os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"),
    ]
    for path in possible_paths:
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            key, val = line.split("=", 1)
                            key = key.strip()
                            val = val.strip().strip("'\"")
                            if key and not os.getenv(key):
                                os.environ[key] = val
                                logger.info(f"Loaded env var from {path}: {key}")
                break
            except Exception as e:
                logger.error(f"Error reading env file {path}: {str(e)}")

# Initialize env
load_env_file()
