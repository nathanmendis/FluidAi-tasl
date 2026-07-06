import json
import ast
from typing import Any

def parse_json_safely(content: str) -> Any:
    content = content.strip()
    if content.startswith("```json"):
        content = content[7:]
    elif content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    content = content.strip()
    
    try:
        return json.loads(content)
    except Exception:
        try:
            return ast.literal_eval(content)
        except Exception as e:
            start_arr = content.find("[")
            end_arr = content.rfind("]")
            if start_arr != -1 and end_arr != -1:
                sub_content = content[start_arr:end_arr+1]
                try:
                    return json.loads(sub_content)
                except Exception:
                    try:
                        return ast.literal_eval(sub_content)
                    except Exception:
                        pass
            raise e
