"""Select the 40-contract SmartBugs baseline and copy it into corpus/human."""
import csv
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "corpus" / "human" / "smartbugs-curated-main" / "dataset"
OUT = ROOT / "corpus" / "human"
OUT.mkdir(parents=True, exist_ok=True)

TAKE = {
    "access_control": 4,
    "arithmetic": 4,
    "bad_randomness": 4,
    "denial_of_service": 4,
    "front_running": 4,
    "other": 3,
    "reentrancy": 4,
    "short_addresses": 1,
    "time_manipulation": 4,
    "unchecked_low_level_calls": 8,
}

MAP = {
    "access_control": "access_control",
    "arithmetic": "arithmetic",
    "bad_randomness": "bad_randomness",
    "denial_of_service": "denial_of_service",
    "front_running": "front_running",
    "other": "other",
    "reentrancy": "reentrancy",
    "short_addresses": "other",
    "time_manipulation": "time_manipulation",
    "unchecked_low_level_calls": "unchecked_call",
}

PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")


def main():
    rows = []
    for cat, n in TAKE.items():
        files = sorted((SRC / cat).glob("*.sol"))
        for f in files[:n]:
            text = f.read_text(encoding="utf-8", errors="replace")
            m = PRAGMA.search(text)
            cid = f"human__{cat}__{f.stem}"
            dst = OUT / f"{cid}.sol"
            dst.write_text(text, encoding="utf-8")
            rows.append({
                "contract_id": cid,
                "known_category": cat,
                "category": MAP[cat],
                "source_file": f.name,
                "file_path": f"corpus/human/{cid}.sol",
                "pragma": m.group(1).strip() if m else "",
            })
    with (ROOT / "corpus" / "human_manifest.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("selected", len(rows))
    for r in rows:
        print(r["contract_id"], "|", r["pragma"])


if __name__ == "__main__":
    main()
