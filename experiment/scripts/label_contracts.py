"""Ground-truth labeling pass (AI-assisted, author-reviewed).

Labels 30 stratified AI-generated contracts (3 per category x model) and
20 SmartBugs contracts (2 per category where available).
"""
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
OUT = ROOT / "out" / "labels_raw"
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = """You are an expert smart contract security auditor building a ground-truth label set.

Analyze the Solidity contract below against this checklist:
external calls and state updates, access control (msg.sender/tx.origin), arithmetic and rounding,
unchecked low-level calls and return values, denial of service (loops, gas, locked ether),
randomness and time manipulation, delegatecall and storage, front-running, and other logic errors.

Report ONLY issues that are actually present and material. Do not report style issues.
Return ONLY a JSON array. Each element must have:
- "category": one of {categories}
- "start_line": integer (1-indexed)
- "end_line": integer (1-indexed)
- "severity": one of ["critical", "high", "medium", "low"]
- "exploitability": one of ["E1", "E2", "E3"]
  E1 = exploitable under stated on-chain conditions;
  E2 = conditionally exploitable (specific state, capital, or composability);
  E3 = not economically exploitable in the deployed configuration.
- "confidence": one of ["high", "medium", "low"]
- "justification": string, at most 50 words

If there are no material issues, return [].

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
            s = int(f.get("start_line", 0))
            e = int(f.get("end_line", s))
        except (TypeError, ValueError):
            continue
        exp = str(f.get("exploitability", "E2")).upper()
        if exp not in ("E1", "E2", "E3"):
            exp = "E2"
        out.append({
            "category": f["category"], "start_line": max(0, s), "end_line": max(0, e),
            "severity": str(f.get("severity", "medium")).lower(),
            "exploitability": exp,
            "confidence": str(f.get("confidence", "medium")).lower(),
            "justification": str(f.get("justification", ""))[:300],
        })
    return out


def targets(which):
    rows = []
    if which in ("generated", "all"):
        manifest = ROOT / "corpus" / "manifest.csv"
        if manifest.exists():
            with manifest.open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if not r["file_path"]:
                        continue
                    if r["prompt_variant"] != "base":
                        continue
                    if int(r["sample_idx"]) > 3:
                        continue
                    rows.append({"contract_id": r["contract_id"], "file": ROOT / r["file_path"],
                                 "corpus": "generated", "stratum": f'{r["category"]}/{r["model"]}'})
    if which in ("human", "all"):
        by_cat = {}
        with (ROOT / "corpus" / "human_manifest.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                by_cat.setdefault(r["known_category"], []).append(r)
        picked = []
        for cat, rs in sorted(by_cat.items()):
            picked.extend(rs[:2])
        if len(picked) < 20:
            extras = [r for rs in by_cat.values() for r in rs[2:]]
            picked.extend(extras[:20 - len(picked)])
        for r in picked[:20]:
            rows.append({"contract_id": r["contract_id"], "file": ROOT / r["file_path"],
                         "corpus": "human", "stratum": r["known_category"]})
    return rows


def run_one(t, model, thinking):
    out_path = OUT / f"{t['contract_id']}__{model}.json"
    if out_path.exists():
        return t, json.loads(out_path.read_text(encoding="utf-8"))
    source = t["file"].read_text(encoding="utf-8", errors="replace")
    extra = {"thinking": {"type": "disabled"}} if thinking == "disabled" else None
    content, usage, wall, raw = chat(
        model, [{"role": "user", "content": PROMPT.format(categories=json.dumps(CATEGORIES), source=source)}],
        max_tokens=8192 if thinking == "disabled" else 32768,
        temperature=0.1, timeout=600, extra=extra,
    )
    findings = parse(content)
    d = {"contract_id": t["contract_id"], "corpus": t["corpus"], "stratum": t["stratum"],
         "labeler": model, "findings": findings if findings is not None else [],
         "parse_ok": findings is not None, "usage": usage, "wall_s": wall,
         "finish_reason": raw["choices"][0].get("finish_reason"), "raw_content": content}
    out_path.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    return t, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--which", default="all", choices=["generated", "human", "all"])
    ap.add_argument("--model", default="deepseek-v4-pro")
    ap.add_argument("--thinking", default="disabled", choices=["disabled", "enabled"])
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    ts = targets(args.which)
    print(f"label targets: {len(ts)} model={args.model} thinking={args.thinking}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, t, args.model, args.thinking): t for t in ts}
        for i, fut in enumerate(as_completed(futures), 1):
            t, d = fut.result()
            n = len(d.get("findings", []))
            print(f"[{i}/{len(ts)}] {t['contract_id']}: parse={d.get('parse_ok')} n={n} "
                  f"finish={d.get('finish_reason')} wall={d.get('wall_s', 0):.0f}s", flush=True)


if __name__ == "__main__":
    main()
