"""Compare static-filter variants for the hybrid configuration."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import analyze as A

labels_all = A.load_final_labels()
labels = A.material(labels_all)
labels_by = A.by_contract(labels)
static_all = A.load_static()
llm_by = A.by_contract(A.load_llm())

gen = sorted({r["contract_id"] for r in labels_all if r["corpus"] == "generated"})
hum = sorted({r["contract_id"] for r in labels_all if r["corpus"] == "human"})
for p in (A.ROOT / "out" / "labels_final").glob("*.json"):
    cid = json.loads(p.read_text(encoding="utf-8"))["contract_id"]
    (hum if cid.startswith("human__") else gen).append(cid) if cid not in gen + hum else None
ids = gen + hum

FILTERS = {
    "all": lambda f: True,
    "hm": lambda f: f["impact"] in ("High", "Medium"),
    "no_ts": lambda f: f["check"] != "timestamp",
    "hm_plus_llc": lambda f: f["impact"] in ("High", "Medium") or f["check"] == "low-level-calls",
    "high_conf": lambda f: f["confidence"] == "High",
}

for name, fn in FILTERS.items():
    static_by = A.by_contract([f for f in static_all if fn(f)])
    for mode in ("static", "hybrid"):
        tp = fp = fn_ = 0
        for cid in ids:
            fs = static_by[cid] if mode == "static" else A.merge_hybrid(static_by[cid], llm_by[cid])
            t, p, n, _ = A.score(fs, labels_by[cid])
            tp += t; fp += p; fn_ += n
        p, r, f1 = A.prf(tp, fp, fn_)
        print(f"{name:10s} {mode:7s} TP={tp:3d} FP={fp:3d} FN={fn_:3d} P={p:.3f} R={r:.3f} F1={f1:.3f}")
