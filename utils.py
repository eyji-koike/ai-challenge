import hashlib
import json
import os


def _hash_prompt(stage: str, payload: dict) -> str:
    blob = json.dumps({"stage": stage, "payload": payload}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()

def ensure_dir(p): os.makedirs(p, exist_ok=True)

def cached_call_json(cache_dir: str, stage: str, fn, sys_msg, user_msg, expect_object=False, key=None, required_keys=None):
    ensure_dir(cache_dir)
    payload = {"system": sys_msg["content"], "user": user_msg["content"]}
    h = _hash_prompt(stage, payload)
    path = os.path.join(cache_dir, f"{stage}-{h}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        raw = fn([sys_msg, user_msg])        
        data = json.loads(raw)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    if key is not None:
        data = data[key]
    if required_keys:
        for k in required_keys:
            if k not in data:
                raise RuntimeError(f"Cached LLM JSON missing key: {k}")
    return data