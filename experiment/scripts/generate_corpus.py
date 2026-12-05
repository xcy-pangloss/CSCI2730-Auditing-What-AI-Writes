"""Generate the 72-contract corpus with DeepSeek flash/pro.

Layout:
  corpus/generated/<contract_id>.sol
  out/raw_gen/<contract_id>.json
  corpus/manifest.csv
"""
import csv
import datetime as dt
import json
import pathlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from ds_client import chat
from prompts import PROMPTS, SECURITY_SUFFIX, CATEGORIES, MODELS
ROOT = pathlib.Path(__file__).resolve().parent.parent
GEN = ROOT / "corpus" / "generated"
RAW = ROOT / "out" / "raw_gen"
GEN.mkdir(parents=True, exist_ok=True)
RAW.mkdir(parents=True, exist_ok=True)

FENCE = re.compile(r"```(?:solidity|Solidity)?\s*(.*?)```", re.S)


def extract_source(text):
    m = FENCE.search(text)
    src = m.group(1) if m else text
    src = src.strip()
    # Drop leading prose before the first SPDX/pragma/contract token.
    lines = src.splitlines()
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("// SPDX") or s.startswith("pragma solidity") or s.startswith("contract "):
            start = i
            break
    if start is not None:
        lines = lines[start:]
    return "\n".join(lines).strip()


def build_tasks():
    tasks = []
    for cat in CATEGORIES:
        for tag, model in MODELS.items():
            for s in range(1, 7):
                cid = f"{cat}__{tag}__s{s}"
                tasks.append({
                    "contract_id": cid,
                    "category": cat,
                    "model_tag": tag,
                    "model": model,
                    "sample": s,
                    "variant": "base",
                    "prompt": PROMPTS[cat],
                })
    for tag, model in MODELS.items():
        for variant, prompt in (("base", PROMPTS["dao"]), ("secaware", PROMPTS["dao"] + SECURITY_SUFFIX)):
            for s in range(7, 10):
                cid = f"dao__{tag}__{variant}__s{s}"
                tasks.append({
                    "contract_id": cid,
                    "category": "dao",
                    "model_tag": tag,
                    "model": model,
                    "sample": s,
                    "variant": variant,
                    "prompt": prompt,
                })
    return tasks


def run_one(task):
    content, usage, wall, raw = chat(
        task["model"],
        [{"role": "user", "content": task["prompt"]}],
        max_tokens=8192,
        temperature=0.7,
        timeout=600,
        extra={"thinking": {"type": "disabled"}},
    )
    src = extract_source(content)
    finish = raw["choices"][0].get("finish_reason")
    (RAW / f"{task['contract_id']}.json").write_text(
        json.dumps({
            "contract_id": task["contract_id"],
            "model": task["model"],
            "usage": usage,
            "wall_s": wall,
            "finish_reason": finish,
            "raw_content": content,
            "extracted_source": src,
            "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        }, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    ok = ("pragma solidity" in src and "contract" in src and src.rstrip().endswith("}"))
    if ok:
        (GEN / f"{task['contract_id']}.sol").write_text(src + "\n", encoding="utf-8")
    return {
        "contract_id": task["contract_id"],
        "category": task["category"],
        "model": task["model_tag"],
        "model_id": task["model"],
        "sample_idx": task["sample"],
        "prompt_variant": task["variant"],
        "file_path": f"corpus/generated/{task['contract_id']}.sol" if ok else "",
        "solc_version": "0.8.24",
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "temperature": 0.7,
        "top_p": 0.95,
        "thinking": "disabled",
        "extract_ok": ok,
        "chars": len(src),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
        "wall_s": round(wall, 1),
        "finish_reason": finish,
    }


def row_from_raw(task):
    rp = RAW / f"{task['contract_id']}.json"
    if not rp.exists():
        return None
    d = json.loads(rp.read_text(encoding="utf-8"))
    src = d.get("extracted_source", "")
    ok = ("pragma solidity" in src and "contract" in src and src.rstrip().endswith("}"))
    usage = d.get("usage", {})
    return {
        "contract_id": task["contract_id"], "category": task["category"],
        "model": task["model_tag"], "model_id": task["model"], "sample_idx": task["sample"],
        "prompt_variant": task["variant"],
        "file_path": f"corpus/generated/{task['contract_id']}.sol" if ok else "",
        "solc_version": "0.8.24", "generated_at": d.get("generated_at", ""),
        "temperature": 0.7, "top_p": 0.95, "thinking": "disabled",
        "extract_ok": ok, "chars": len(src),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
        "wall_s": round(d.get("wall_s", 0), 1), "finish_reason": d.get("finish_reason"),
    }


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="regenerate every contract")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    all_tasks = build_tasks()
    manifest_path = ROOT / "corpus" / "manifest.csv"
    existing = {}
    if manifest_path.exists():
        with manifest_path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing[row["contract_id"]] = row

    def is_done(task):
        if args.force:
            return False
        p = GEN / f"{task['contract_id']}.sol"
        return p.exists() and p.stat().st_size > 100

    tasks = [t for t in all_tasks if not is_done(t)]
    print(f"tasks total={len(all_tasks)} todo={len(tasks)}", flush=True)
    rows = []
    for t in all_tasks:
        if is_done(t):
            rows.append(existing.get(t["contract_id"]) or row_from_raw(t))
    rows = [r for r in rows if r]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, t): t for t in tasks}
        for i, fut in enumerate(as_completed(futures), 1):
            t = futures[fut]
            try:
                row = fut.result()
                rows.append(row)
                print(f"[{i}/{len(tasks)}] {row['contract_id']}: ok={row['extract_ok']} "
                      f"chars={row['chars']} out_tok={row['completion_tokens']} wall={row['wall_s']}s",
                      flush=True)
            except Exception as exc:
                print(f"[{i}/{len(tasks)}] {t['contract_id']} FAILED: {exc}", flush=True)
                rows.append({
                    "contract_id": t["contract_id"], "category": t["category"],
                    "model": t["model_tag"], "model_id": t["model"], "sample_idx": t["sample"],
                    "prompt_variant": t["variant"], "file_path": "", "solc_version": "0.8.24",
                    "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "temperature": 0.7, "top_p": 0.95, "extract_ok": False, "chars": 0,
                    "prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0,
                    "wall_s": 0, "finish_reason": "error",
                })
    fields = list(rows[0].keys())
    with (ROOT / "corpus" / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["contract_id"]))
    print("written manifest with", len(rows), "rows")


if __name__ == "__main__":
    main()
