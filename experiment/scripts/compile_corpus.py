"""Compile every contract with the matching solc; record success and bytecode size."""
import csv
import json
import os
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv" / "Scripts"
SOLC_SELECT = VENV / "solc-select.exe"
SOLC = VENV / "solc.exe"
OUT = ROOT / "out" / "build"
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
    return {4: "0.4.26", 5: "0.5.17", 6: "0.6.12", 7: "0.7.6"}.get(minor if major == 0 else 8, "0.8.24")


def load_targets():
    targets = []
    manifest = ROOT / "corpus" / "manifest.csv"
    if manifest.exists():
        with manifest.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["file_path"]:
                    targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                                    "corpus": "generated"})
    else:
        for p in sorted((ROOT / "corpus" / "generated").glob("*.sol")):
            targets.append({"contract_id": p.stem, "file": p, "corpus": "generated"})
    with (ROOT / "corpus" / "human_manifest.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            targets.append({"contract_id": row["contract_id"], "file": ROOT / row["file_path"],
                            "corpus": "human"})
    return targets


def main():
    targets = load_targets()
    env = os.environ.copy()
    env["PATH"] = str(VENV) + os.pathsep + env.get("PATH", "")
    rows = []
    current = None
    for i, t in enumerate(targets, 1):
        text = t["file"].read_text(encoding="utf-8", errors="replace")
        solc = pick_solc(text)
        if solc != current:
            subprocess.run([str(SOLC_SELECT), "use", solc], capture_output=True, text=True)
            current = solc
        build_dir = OUT / t["contract_id"]
        build_dir.mkdir(exist_ok=True)
        proc = subprocess.run(
            [str(SOLC), "--bin", "--abi", "--overwrite", "-o", str(build_dir), str(t["file"])],
            capture_output=True, text=True, env=env, timeout=120,
        )
        bins = list(build_dir.glob("*.bin"))
        abis = list(build_dir.glob("*.abi"))
        size = 0
        if bins:
            size = max(len(b.read_text(encoding="utf-8", errors="replace").strip()) // 2 for b in bins)
        ok = proc.returncode == 0 and bool(bins)
        rows.append({
            "contract_id": t["contract_id"], "corpus": t["corpus"], "solc": solc,
            "compile_ok": ok, "n_contracts": len(bins), "max_bytecode_bytes": size,
            "warnings": proc.stderr.lower().count("warning:"),
            "returncode": proc.returncode,
            "error": "" if ok else (proc.stderr or proc.stdout)[-300:].replace("\n", " "),
        })
        if i % 10 == 0:
            print(f"[{i}/{len(targets)}] {t['contract_id']} ok={ok} size={size}", flush=True)
    with (ROOT / "out" / "compile_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    ok_gen = sum(1 for r in rows if r["corpus"] == "generated" and r["compile_ok"])
    n_gen = sum(1 for r in rows if r["corpus"] == "generated")
    ok_h = sum(1 for r in rows if r["corpus"] == "human" and r["compile_ok"])
    n_h = sum(1 for r in rows if r["corpus"] == "human")
    print(f"generated {ok_gen}/{n_gen} compile; human {ok_h}/{n_h} compile", flush=True)


if __name__ == "__main__":
    main()
