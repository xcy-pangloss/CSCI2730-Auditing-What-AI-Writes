"""Minimal DeepSeek chat client used by the experiment scripts.

Reads the key from the local router config at runtime; never prints or stores it.
"""
import json
import pathlib
import time
import requests

CFG = pathlib.Path.home() / ".claude" / "router" / "config.json"
BASE = "https://api.deepseek.com/v1"


def _key():
    data = json.loads(CFG.read_text(encoding="utf-8"))
    return data["providers"]["deepseek"]["api_key"]


def chat(model, messages, max_tokens=4096, temperature=0.7, retries=4, timeout=180, extra=None):
    """Return (content, usage, wall_seconds, raw_response)."""
    headers = {"Authorization": f"Bearer {_key()}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if extra:
        payload.update(extra)
    last_error = None
    for attempt in range(retries):
        t0 = time.time()
        try:
            r = requests.post(f"{BASE}/chat/completions", headers=headers, json=payload, timeout=timeout)
            wall = time.time() - t0
            if r.status_code == 200:
                d = r.json()
                msg = d["choices"][0]["message"]
                content = msg.get("content") or ""
                return content, d.get("usage", {}), wall, d
            if r.status_code in (429, 500, 502, 503, 504):
                last_error = f"HTTP {r.status_code}: {r.text[:160]}"
                time.sleep(2 ** attempt + 1)
                continue
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        except requests.RequestException as exc:
            last_error = repr(exc)
            time.sleep(2 ** attempt + 1)
    raise RuntimeError(f"chat failed after {retries} attempts: {last_error}")
