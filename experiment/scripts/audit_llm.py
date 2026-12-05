"""LLM audit stage: ask DeepSeek for structured findings per contract."""
import argparse
import csv
import json
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ds_client import chat
from taxonomy import CATEGORIES

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "llm"
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = """You are a smart contract security auditor. Analyze the Solidity contract below.

Return ONLY a JSON array. Each element must have:
- "category": one of {categories}
- "start_line": integer (1-indexed)
- "end_line": integer (1-indexed)
- "severity": one of ["critical", "high", "medium", "low", "informational"]
- "confidence": one of ["high", "medium", "low"]
- "explanation": string, at most 60 words
- "suggested_fix": string, at most 40 words

Only report issues that are actually present in this contract. If there are no findings, return [].

Contract:
```solidity
{source}
```"""


def parse_json_array(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, list):
        return None
    clean = []
    for f in data:
        if not isinstance(f, dict):
            continue
        if f.get("category") not in CATEGORIES:
            continue
        try:
            s = int(f.get("start_line", 0))
            e = int(f.get("end_line", s))
        except (TypeError, ValueError):
            continue
        clean.append({
            "category": f["category"],
            "start_line": max(0, s),
            "end_line": max(0, e),
            "severity": str(f.get("severity", "medium")).lower(),
            "confidence": str(f.get("confidence", "medium")).lower(),
            "explanation": str(f.get("explanation", ""))[:400],
            "suggested_fix": str(f.get("suggested_fix", ""))[:300],
        })
    return clean


def load_targets(corpus):
    targets = []
    if corpus in ("generated", "all"):
        with (ROOT / "corpus" / "manifest.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["file_path"]:
                    targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                                    "corpus": "generated"})
    if corpus in ("human", "all"):
        with (ROOT / "corpus" / "human_manifest.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                                "corpus": "human"})
    return targets


def run_one(t, model):
    out_path = OUT / f"{t['contract_id']}.json"
    if out_path.exists():
        try:
            d = json.loads(out_path.read_text(encoding="utf-8"))
            if "findings" in d:
                return t, None
        except Exception:
            pass
    source = t["file"].read_text(encoding="utf-8", errors="replace")
    prompt = PROMPT.format(categories=json.dumps(CATEGORIES), source=source)
    content, usage, wall, raw = chat(
        model, [{"role": "user", "content": prompt}],
        max_tokens=32768, temperature=0.2, timeout=600,
    )
    findings = parse_json_array(content)
    finish = raw["choices"][0].get("finish_reason")
    d = {
        "contract_id": t["contract_id"], "corpus": t["corpus"], "model": model,
        "findings": findings if findings is not None else [],
        "parse_ok": findings is not None,
        "usage": usage, "wall_s": wall, "finish_reason": finish,
        "raw_content": content,
    }
    out_path.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    return t, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="all", choices=["generated", "human", "all"])
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    targets = load_targets(args.corpus)
    print(f"audit targets: {len(targets)} model={args.model}", flush=True)
    rows = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, t, args.model): t for t in targets}
        for i, fut in enumerate(as_completed(futures), 1):
            t, d = fut.result()
            if d is None:
                done += 1
                print(f"[{i}/{len(targets)}] {t['contract_id']}: cached", flush=True)
                continue
            n = len(d["findings"])
            print(f"[{i}/{len(targets)}] {t['contract_id']}: parse={d['parse_ok']} findings={n} "
                  f"finish={d['finish_reason']} wall={d['wall_s']:.0f}s", flush=True)
    # consolidate
    for path in sorted(OUT.glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        for f in d.get("findings", []):
            rows.append({
                "contract_id": d["contract_id"], "corpus": d["corpus"], "tool": "llm",
                "category": f["category"], "severity": f["severity"], "confidence": f["confidence"],
                "start_line": f["start_line"], "end_line": f["end_line"],
                "description": f["explanation"], "suggested_fix": f["suggested_fix"],
            })
    if rows:
        with (ROOT / "out" / "findings_llm.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print("consolidated findings:", len(rows), flush=True)


if __name__ == "__main__":
    main()
