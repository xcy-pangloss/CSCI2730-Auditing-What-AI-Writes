"""Adjudicate the two independent label sets into a final ground-truth list."""
import json
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ds_client import chat
from taxonomy import CATEGORIES

FORCE = "--force" in sys.argv

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "out" / "labels_raw"
OUT = ROOT / "out" / "labels_final"
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = """You are the adjudicator for a smart-contract ground-truth label set.

Two auditors independently labeled the same contract. Their findings are below.
Produce the FINAL ground-truth list by merging them:
- Merge findings with the same category and overlapping or adjacent line ranges.
- When two findings cover the same code but disagree on category, choose the most specific applicable category.
- Keep every confirmed code issue, including E3 (not economically exploitable) findings; exploitability is recorded, not used to discard findings.
- Drop only style observations, non-issues, and low-severity E3 items. Keep medium/high severity findings even when E3.
- Do not invent findings that neither auditor reported, unless a critical issue is unmistakably present.

Return ONLY a JSON array. Each element must have:
- "category": one of {categories}
- "start_line": integer, "end_line": integer
- "severity": one of ["critical", "high", "medium", "low"]
- "exploitability": one of ["E1", "E2", "E3"]
- "confidence": one of ["high", "medium", "low"]
- "justification": string, at most 50 words

Auditor A (primary):
{a}

Auditor B (second pass):
{b}

Contract:
```solidity
{source}
```"""


def parse(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, list):
        return None
    out = []
    for f in data:
        if not isinstance(f, dict) or f.get("category") not in CATEGORIES:
            continue
        try:
            s = int(f.get("start_line", 0)); e = int(f.get("end_line", s))
        except (TypeError, ValueError):
            continue
        out.append({
            "category": f["category"], "start_line": max(0, s), "end_line": max(0, e),
            "severity": str(f.get("severity", "medium")).lower(),
            "exploitability": str(f.get("exploitability", "E2")).upper(),
            "confidence": str(f.get("confidence", "medium")).lower(),
            "justification": str(f.get("justification", ""))[:300],
        })
    return out


def load_one(cid, model):
    p = RAW / f"{cid}__{model}.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("findings", [])


def run_one(cid):
    out_path = OUT / f"{cid}.json"
    if out_path.exists() and not FORCE:
        return cid, json.loads(out_path.read_text(encoding="utf-8"))
    pro = load_one(cid, "deepseek-v4-pro")
    flash = load_one(cid, "deepseek-flash")
    if not flash:
        # only one label set available
        final = pro
        out_path.write_text(json.dumps({"contract_id": cid, "findings": final}, indent=2), encoding="utf-8")
        return cid, {"findings": final}
    src = None
    for base in (ROOT / "corpus" / "generated", ROOT / "corpus" / "human"):
        p = base / f"{cid}.sol"
        if p.exists():
            src = p.read_text(encoding="utf-8", errors="replace")
            break
    content, usage, wall, raw = chat(
        "deepseek-v4-pro",
        [{"role": "user", "content": PROMPT.format(
            categories=json.dumps(CATEGORIES),
            a=json.dumps(pro, indent=1), b=json.dumps(flash, indent=1), source=src)}],
        max_tokens=8192, temperature=0, timeout=300,
        extra={"thinking": {"type": "disabled"}},
    )
    final = parse(content)
    d = {"contract_id": cid, "findings": final if final is not None else pro,
         "parse_ok": final is not None, "n_a": len(pro), "n_b": len(flash),
         "usage": usage, "wall_s": wall}
    out_path.write_text(json.dumps(d, indent=2), encoding="utf-8")
    return cid, d


def main():
    ids = sorted({p.name.split("__deepseek")[0] for p in RAW.glob("*__deepseek-v4-pro.json")})
    print("adjudicate:", len(ids), flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(run_one, cid): cid for cid in ids}
        for i, fut in enumerate(as_completed(futures), 1):
            cid, d = fut.result()
            print(f"[{i}/{len(ids)}] {cid}: final={len(d.get('findings', []))} "
                  f"a={d.get('n_a')} b={d.get('n_b')} parse={d.get('parse_ok')}", flush=True)


if __name__ == "__main__":
    main()
