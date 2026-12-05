"""Run Slither over the corpus in parallel, normalized to taxonomy categories."""
import argparse
import csv
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from taxonomy import CHECK_MAP

ROOT = pathlib.Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv" / "Scripts"
SLITHER = VENV / "slither.exe"
SOLC_SELECT = VENV / "solc-select.exe"
OUT = ROOT / "out" / "slither"
OUT.mkdir(parents=True, exist_ok=True)

PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")


def pick_solc(text):
    m = PRAGMA.search(text)
    if not m:
        return "0.8.24"
    nums = re.findall(r"(\d+)\.(\d+)\.(\d+)", m.group(1))
    if not nums:
        return "0.8.24"
    major, minor, _ = (int(x) for x in nums[0])
    if major == 0 and minor == 4:
        return "0.4.26"
    if major == 0 and minor == 5:
        return "0.5.17"
    if major == 0 and minor == 6:
        return "0.6.12"
    if major == 0 and minor == 7:
        return "0.7.6"
    return "0.8.24"


def load_targets(corpus):
    targets = []
    if corpus in ("generated", "all"):
        manifest = ROOT / "corpus" / "manifest.csv"
        with manifest.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["file_path"]:
                    targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                                    "corpus": "generated", "category": row["category"]})
    if corpus in ("human", "all"):
        with (ROOT / "corpus" / "human_manifest.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                                "corpus": "human", "category": row["category"]})
    return targets


def lines_of(det):
    lines = []
    for el in det.get("elements", []):
        lines.extend(el.get("source_mapping", {}).get("lines") or [])
    if not lines:
        return 0, 0
    return min(lines), max(lines)


def run_one(t, env):
    out_json = OUT / f"{t['contract_id']}.json"
    if out_json.exists():
        out_json.unlink()
    cmd = [str(SLITHER), str(t["file"]), "--json", str(out_json), "--exclude-dependencies"]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=300)
        wall = time.time() - t0
    except subprocess.TimeoutExpired:
        return [], {"contract_id": t["contract_id"], "corpus": t["corpus"], "solc": "",
                    "slither_ok": False, "detectors": 0, "wall_s": 300, "returncode": -1,
                    "error": "timeout"}
    ok = out_json.exists()
    findings = []
    n = 0
    error = ""
    if ok:
        try:
            data = json.loads(out_json.read_text(encoding="utf-8"))
            dets = data.get("results", {}).get("detectors", [])
            n = len(dets)
            for d in dets:
                cat = CHECK_MAP.get(d.get("check", ""))
                if not cat:
                    continue
                s, e = lines_of(d)
                findings.append({
                    "contract_id": t["contract_id"], "corpus": t["corpus"], "tool": "slither",
                    "check": d.get("check", ""), "category": cat,
                    "impact": d.get("impact", ""), "confidence": d.get("confidence", ""),
                    "start_line": s, "end_line": e,
                    "description": (d.get("description") or "").replace("\n", " ")[:500],
                })
        except Exception as exc:
            ok = False
            error = repr(exc)
    else:
        error = (proc.stderr or proc.stdout or "")[-300:].replace("\n", " ")
    return findings, {"contract_id": t["contract_id"], "corpus": t["corpus"],
                      "solc": pick_solc(t["file"].read_text(encoding="utf-8", errors="replace")),
                      "slither_ok": ok, "detectors": n, "wall_s": round(wall, 1),
                      "returncode": proc.returncode, "error": error}


def process(corpus, workers):
    targets = load_targets(corpus)
    print(f"{corpus}: {len(targets)} targets, workers={workers}", flush=True)
    # set solc once for the corpus (all generated 0.8.x, all human 0.4.x)
    versions = sorted({pick_solc(t["file"].read_text(encoding="utf-8", errors="replace")) for t in targets})
    env = os.environ.copy()
    env["PATH"] = str(VENV) + os.pathsep + env.get("PATH", "")
    findings, meta = [], []
    for solc in versions:
        subprocess.run([str(SOLC_SELECT), "use", solc], capture_output=True, text=True)
        subset = [t for t in targets
                  if pick_solc(t["file"].read_text(encoding="utf-8", errors="replace")) == solc]
        print(f"  solc {solc}: {len(subset)} contracts", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(run_one, t, env): t for t in subset}
            for i, fut in enumerate(as_completed(futures), 1):
                fs, m = fut.result()
                findings.extend(fs); meta.append(m)
                if i % 10 == 0 or not m["slither_ok"]:
                    print(f"  [{i}/{len(subset)}] {m['contract_id']}: ok={m['slither_ok']} "
                          f"dets={m['detectors']} wall={m['wall_s']}s", flush=True)
    return findings, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="all", choices=["generated", "human", "all"])
    ap.add_argument("--workers", type=int, default=5)
    args = ap.parse_args()
    all_findings, all_meta = [], []
    for corpus in (["generated", "human"] if args.corpus == "all" else [args.corpus]):
        f, m = process(corpus, args.workers)
        all_findings.extend(f); all_meta.extend(m)
    with (ROOT / "out" / "findings_static.csv").open("w", newline="", encoding="utf-8") as fh:
        fields = ["contract_id", "corpus", "tool", "check", "category", "impact",
                  "confidence", "start_line", "end_line", "description"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader(); w.writerows(all_findings)
    with (ROOT / "out" / "slither_runs.csv").open("w", newline="", encoding="utf-8") as fh:
        fields = ["contract_id", "corpus", "solc", "slither_ok", "detectors", "wall_s",
                  "returncode", "error"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader(); w.writerows(all_meta)
    print(f"done: {len(all_findings)} findings, {len(all_meta)} runs", flush=True)


if __name__ == "__main__":
    main()
