# --- replace build_llm in rag_gen_faiss.py ---
import socket
import time
from typing import Callable, Dict, List, Optional
import json, urllib.request

LLMFn = Callable[[List[Dict[str, str]]], str]


def _http_json(url: str, body: dict, headers: dict = None, timeout: int = 180, retries: int = 3, backoff: float = 1.7) -> dict:
    data = json.dumps(body).encode()
    last_err = None
    for attempt in range(1, retries+1):
        try:
            req = urllib.request.Request(url, data=data)
            req.add_header("Content-Type", "application/json")
            if headers:
                for k, v in headers.items():
                    req.add_header(k, v)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, socket.timeout, TimeoutError) as e:
            last_err = e
            if attempt == retries: raise
            time.sleep(backoff ** attempt)
    raise last_err


def build_llm(spec: str, api_key: Optional[str], timeout: int, max_tokens: int) -> LLMFn:
    if spec.startswith("ollama:"):
        model = spec.split(":", 1)[1]
        endpoint = "http://localhost:11434/api/chat"
        def call(messages: List[Dict[str, str]]) -> str:
            body = {"model": model, "messages": messages, "stream": False, "format": "json"}
            resp = _http_json(endpoint, body, timeout=timeout)
            return resp.get("message", {}).get("content", "").strip()
        return call
    if spec.startswith("openai:"):
        model = spec.split(":", 1)[1]
        if not api_key:
            raise RuntimeError("--api_key required for OpenAI backend")
        endpoint = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        def call(messages: List[Dict[str, str]]):
            body = {"model": model, "messages": messages, "temperature": 0.6, "max_tokens": max_tokens}
            resp = _http_json(endpoint, body, headers=headers, timeout=timeout)
            return resp["choices"][0]["message"]["content"].strip()
        return call
    raise RuntimeError(f"Unknown LLM spec: {spec}")