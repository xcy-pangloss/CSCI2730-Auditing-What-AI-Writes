"""Compute coverage, cost, exploitability, and sensitivity metrics from the experiment outputs."""
import csv
import glob
import json
import pathlib
import statistics
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)
(OUT / "tables").mkdir(exist_ok=True)

CATS = [
    "reentrancy", "access_control", "arithmetic", "unchecked_call",
    "denial_of_service", "bad_randomness", "front_running",
    "time_manipulation", "delegatecall", "other",
]
SEV_W = {"critical": 10, "high": 5, "medium": 2, "low": 1}
KNOWN_MAP = {
    "access_control": "access_control", "arithmetic": "arithmetic",
    "bad_randomness": "bad_randomness", "denial_of_service": "denial_of_service",
    "front_running": "front_running", "other": "other", "reentrancy": "reentrancy",
    "short_addresses": "other", "time_manipulation": "time_manipulation",
    "unchecked_low_level_calls": "unchecked_call",
}
PRICE_IN = 0.15 / 1e6   # USD per token, flash off-peak
PRICE_OUT = 0.60 / 1e6


def overlap(a, b, tol=5):
    a_s, a_e = a
    b_s, b_e = b
    if a_s == 0 or b_s == 0:
        return True
    return not (a_e + tol < b_s or b_e + tol < a_s)


def load_final_labels():
    rows = []
    for p in sorted((ROOT / "out" / "labels_final").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        cid = d["contract_id"]
        corpus = "human" if cid.startswith("human__") else "generated"
        for i, f in enumerate(d.get("findings", [])):
            rows.append({
                "contract_id": cid, "corpus": corpus,
                "finding_id": f"{cid}#f{i+1}", "category": f["category"],
                "start_line": f["start_line"], "end_line": f["end_line"],
                "severity": f["severity"], "exploitability": f["exploitability"],
                "confidence": f["confidence"], "justification": f["justification"],
                "labeler": "adjudicated", "stratum": "",
            })
    return rows


def load_labels(labeler="deepseek-v4-pro"):
    rows = []
    for p in sorted((ROOT / "out" / "labels_raw").glob(f"*__{labeler}.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for i, f in enumerate(d.get("findings", [])):
            rows.append({
                "contract_id": d["contract_id"], "corpus": d["corpus"],
                "finding_id": f"{d['contract_id']}#{i+1}", "category": f["category"],
                "start_line": f["start_line"], "end_line": f["end_line"],
                "severity": f["severity"], "exploitability": f["exploitability"],
                "confidence": f["confidence"], "justification": f["justification"],
                "labeler": labeler, "stratum": d.get("stratum", ""),
            })
    return rows


def material(labels):
    """Drop non-material observations (low severity AND not exploitable)."""
    return [r for r in labels if not (r["severity"] == "low" and r["exploitability"] == "E3")]


def load_static():
    rows = []
    path = ROOT / "out" / "findings_static.csv"
    if not path.exists():
        return rows
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            # Main comparison uses triaged static output: High/Medium impact only.
            if r.get("impact") not in ("High", "Medium"):
                continue
            r["start_line"] = int(r["start_line"]); r["end_line"] = int(r["end_line"])
            rows.append(r)
    return rows


def load_llm():
    rows = []
    for p in (ROOT / "out" / "llm").glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        for i, f in enumerate(d.get("findings", [])):
            rows.append({
                "contract_id": d["contract_id"], "corpus": d["corpus"], "tool": "llm",
                "category": f["category"], "severity": f["severity"],
                "confidence": f["confidence"], "start_line": int(f["start_line"]),
                "end_line": int(f["end_line"]), "description": f["explanation"],
                "usage": d.get("usage", {}), "wall_s": d.get("wall_s", 0),
                "parse_ok": d.get("parse_ok", False),
            })
    return rows


def load_audit_meta():
    meta = {}
    for p in (ROOT / "out" / "llm").glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        meta[d["contract_id"]] = {
            "usage": d.get("usage", {}), "wall_s": d.get("wall_s", 0),
            "parse_ok": d.get("parse_ok", False), "corpus": d["corpus"],
        }
    return meta


def load_slither_meta():
    meta = {}
    path = ROOT / "out" / "slither_runs.csv"
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                meta[r["contract_id"]] = {"wall_s": float(r.get("wall_s", 0) or 0),
                                          "ok": r.get("slither_ok") == "True"}
    return meta


def by_contract(findings):
    d = defaultdict(list)
    for f in findings:
        d[f["contract_id"]].append(f)
    return d


def merge_hybrid(static, llm):
    merged = []
    for src, fs in (("static", static), ("llm", llm)):
        for f in fs:
            merged.append(dict(f, source=src))
    merged.sort(key=lambda r: (r["category"], r["start_line"], r["end_line"]))
    out = []
    for f in merged:
        hit = None
        for g in out:
            if g["category"] == f["category"] and overlap(
                    (f["start_line"], f["end_line"]), (g["start_line"], g["end_line"]), tol=2):
                hit = g
                break
        if hit:
            hit["source"] = "both" if hit["source"] != f["source"] else hit["source"]
            hit["start_line"] = min(hit["start_line"], f["start_line"])
            hit["end_line"] = max(hit["end_line"], f["end_line"])
        else:
            out.append(dict(f))
    return out


def score(findings, labels):
    """Greedy one-to-one matching; returns tp, fp, fn, matched label ids."""
    used = [False] * len(findings)
    matched_labels = set()
    for lab in labels:
        for j, f in enumerate(findings):
            if used[j] or f["category"] != lab["category"]:
                continue
            if overlap((lab["start_line"], lab["end_line"]), (f["start_line"], f["end_line"])):
                used[j] = True
                matched_labels.add(lab["finding_id"])
                break
    tp = sum(used)
    fp = len(findings) - tp
    fn = len(labels) - len(matched_labels)
    return tp, fp, fn, matched_labels


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f1, 4)


def main():
    labels_all = load_final_labels()
    labels = material(labels_all)
    labels_by = by_contract(labels)
    static = load_static()
    llm = load_llm()
    static_by = by_contract(static)
    llm_by = by_contract(llm)
    audit_meta = load_audit_meta()
    slither_meta = load_slither_meta()

    gen_ids = sorted({r["contract_id"] for r in labels_all if r["corpus"] == "generated"})
    human_ids = sorted({r["contract_id"] for r in labels_all if r["corpus"] == "human"})
    # include labeled contracts with zero findings
    for p in (ROOT / "out" / "labels_final").glob("*.json"):
        cid = json.loads(p.read_text(encoding="utf-8"))["contract_id"]
        if cid.startswith("human__"):
            if cid not in human_ids:
                human_ids.append(cid)
        elif cid not in gen_ids:
            gen_ids.append(cid)
    gen_ids = sorted(gen_ids); human_ids = sorted(human_ids)
    print("labeled contracts: generated", len(gen_ids), "human", len(human_ids))

    configs = {
        "static": lambda cid: static_by[cid],
        "llm": lambda cid: [dict(f, source="llm") for f in llm_by[cid]],
        "hybrid": lambda cid: merge_hybrid(static_by[cid], llm_by[cid]),
    }

    summary = {"labeled": {"generated": len(gen_ids), "human": len(human_ids)},
               "labels_total": len(labels_all), "labels_material": len(labels),
               "configs": {}, "by_corpus": {}, "categories": {}, "cost": {},
               "exploitability": {}, "sensitivity": {}, "agreement": {}}

    for cname, getter in configs.items():
        tp = fp = fn = 0
        per_cat_tp = defaultdict(int); per_cat_fn = defaultdict(int)
        matched_total = 0
        for cid in gen_ids + human_ids:
            fs = getter(cid)
            labs = labels_by[cid]
            t, p, n, matched = score(fs, labs)
            tp += t; fp += p; fn += n
            matched_total += len(matched)
            for lab in labs:
                if lab["finding_id"] in matched:
                    per_cat_tp[lab["category"]] += 1
                else:
                    per_cat_fn[lab["category"]] += 1
        summary["configs"][cname] = {"tp": tp, "fp": fp, "fn": fn, **dict(zip(("precision", "recall", "f1"), prf(tp, fp, fn)))}
        summary["categories"][cname] = {
            c: {"tp": per_cat_tp[c], "fn": per_cat_fn[c],
                "coverage": round(per_cat_tp[c] / (per_cat_tp[c] + per_cat_fn[c]), 4)
                if per_cat_tp[c] + per_cat_fn[c] else None}
            for c in CATS
        }

    # per-corpus metrics
    for corpus, ids in (("generated", gen_ids), ("human", human_ids)):
        summary["by_corpus"][corpus] = {}
        for cname, getter in configs.items():
            tp = fp = fn = 0
            for cid in ids:
                t, p, n, _ = score(getter(cid), labels_by[cid])
                tp += t; fp += p; fn += n
            summary["by_corpus"][corpus][cname] = {"tp": tp, "fp": fp, "fn": fn,
                                                   **dict(zip(("precision", "recall", "f1"), prf(tp, fp, fn)))}

    # cost (audit meta for labeled contracts)
    cost = {}
    for cname in configs:
        walls, usds = [], []
        for cid in gen_ids + human_ids:
            am = audit_meta.get(cid, {"usage": {}, "wall_s": 0})
            u = am["usage"]
            usd = u.get("prompt_tokens", 0) * PRICE_IN + u.get("completion_tokens", 0) * PRICE_OUT
            sw = slither_meta.get(cid, {}).get("wall_s", 0)
            if cname == "static":
                walls.append(sw); usds.append(0.0)
            elif cname == "llm":
                walls.append(am["wall_s"]); usds.append(usd)
            else:
                walls.append(sw + am["wall_s"]); usds.append(usd)
        cfg = summary["configs"][cname]
        cost[cname] = {
            "mean_wall_s": round(statistics.mean(walls), 2) if walls else 0,
            "mean_usd": round(statistics.mean(usds), 6) if usds else 0,
            "total_usd": round(sum(usds), 4),
            "usd_per_tp": round(sum(usds) / cfg["tp"], 6) if cfg["tp"] else None,
        }
    # marginal cost of hybrid over static
    cs, ch = cost["static"], cost["hybrid"]
    dtp = summary["configs"]["hybrid"]["tp"] - summary["configs"]["static"]["tp"]
    cost["marginal_hybrid"] = {
        "extra_wall_s_per_tp": round((ch["mean_wall_s"] - cs["mean_wall_s"]) / dtp, 2) if dtp else None,
        "extra_usd_per_tp": round((ch["mean_usd"] - cs["mean_usd"]) / dtp, 6) if dtp else None,
        "extra_true_positives": dtp,
    }
    summary["cost"] = cost

    # exploitability + security debt on generated labels
    def exploit_stats(rows, key_fn=None):
        buckets = defaultdict(lambda: {"E1": 0, "E2": 0, "E3": 0, "debt": 0.0, "n": 0})
        for r in rows:
            k = key_fn(r) if key_fn else "all"
            buckets[k][r["exploitability"]] += 1
            buckets[k]["debt"] += SEV_W.get(r["severity"], 1)
            buckets[k]["n"] += 1
        out = {}
        for k, v in buckets.items():
            denom = v["E1"] + v["E2"] + v["E3"]
            out[k] = {**v, "exploitable_ratio": round((v["E1"] + v["E2"]) / denom, 4) if denom else None,
                      "debt_per_contract": None}
        return out

    labels_all_by = by_contract(labels_all)
    gen_labels = [r for r in labels_all if r["corpus"] == "generated"]
    model_key = lambda r: "pro" if "__pro__" in r["contract_id"] else "flash"
    summary["exploitability"]["generated"] = exploit_stats(gen_labels, model_key)
    summary["exploitability"]["generated"]["all"] = exploit_stats(gen_labels)["all"]
    summary["exploitability"]["human"] = exploit_stats([r for r in labels_all if r["corpus"] == "human"])
    # per category (generated)
    summary["exploitability"]["by_category"] = exploit_stats(gen_labels, lambda r: r["category"])
    # debt per contract by model
    for tag in ("flash", "pro"):
        ids = [cid for cid in gen_ids if f"__{tag}__" in cid]
        debts = [sum(SEV_W.get(r["severity"], 1) for r in labels_all_by[cid]) for cid in ids]
        summary["exploitability"].setdefault("debt_by_model", {})[tag] = {
            "contracts": len(ids), "mean_debt": round(statistics.mean(debts), 2) if debts else 0,
            "median_debt": statistics.median(debts) if debts else 0,
        }

    # sensitivity (DAO base s7-9 vs secaware s7-9), using audits and static
    def count_findings(cid):
        return len(llm_by[cid]), len(static_by[cid])

    sens = {}
    for tag in ("flash", "pro"):
        for variant in ("base", "secaware"):
            ids = [f"dao__{tag}__{variant}__s{s}" for s in (7, 8, 9)]
            lc = [count_findings(c)[0] for c in ids if c in llm_by]
            sc = [count_findings(c)[1] for c in ids if c in llm_by]
            sens[f"{tag}/{variant}"] = {
                "contracts": len(lc),
                "mean_llm_findings": round(statistics.mean(lc), 2) if lc else 0,
                "mean_static_findings": round(statistics.mean(sc), 2) if sc else 0,
            }
    summary["sensitivity"] = sens

    # label agreement between pro and flash on generated contracts
    flash_labels = material(load_labels("deepseek-flash"))
    flash_by = by_contract(flash_labels)
    dices = []
    for cid in gen_ids:
        a = labels_by[cid]; b = flash_by.get(cid, [])
        if not b:
            continue
        tp = 0
        used = [False] * len(b)
        for lab in a:
            for j, f in enumerate(b):
                if used[j] or f["category"] != lab["category"]:
                    continue
                if overlap((lab["start_line"], lab["end_line"]), (f["start_line"], f["end_line"])):
                    used[j] = True; tp += 1; break
        denom = len(a) + len(b)
        dices.append(2 * tp / denom if denom else 1.0)
    summary["agreement"] = {"contracts": len(dices),
                            "mean_dice": round(statistics.mean(dices), 4) if dices else None}

    # raw (pre-adjudication) agreement between the two label passes
    pro_raw = by_contract(material(load_labels("deepseek-v4-pro")))
    flash_raw = by_contract(material(load_labels("deepseek-flash")))
    raw_dices = []
    for cid in gen_ids:
        a = pro_raw.get(cid, []); b = flash_raw.get(cid, [])
        if not a or not b:
            continue
        tp = 0; used = [False] * len(b)
        for lab in a:
            for j, f in enumerate(b):
                if used[j] or f["category"] != lab["category"]:
                    continue
                if overlap((lab["start_line"], lab["end_line"]), (f["start_line"], f["end_line"])):
                    used[j] = True; tp += 1; break
        raw_dices.append(2 * tp / (len(a) + len(b)))
    summary["agreement"]["raw_pro_flash"] = round(statistics.mean(raw_dices), 4) if raw_dices else None
    summary["agreement"]["raw_contracts"] = len(raw_dices)

    # line-only matching sensitivity (ignore category)
    def score_any(findings, labs):
        used = [False] * len(findings)
        matched = set()
        for lab in labs:
            for j, f in enumerate(findings):
                if used[j]:
                    continue
                if overlap((lab["start_line"], lab["end_line"]), (f["start_line"], f["end_line"])):
                    used[j] = True
                    matched.add(lab["finding_id"])
                    break
        return sum(used), len(findings) - sum(used), len(labs) - len(matched)

    line_only = {}
    for cname, getter in configs.items():
        tp = fp = fn = 0
        for cid in gen_ids + human_ids:
            t, p, n = score_any(getter(cid), labels_by[cid])
            tp += t; fp += p; fn += n
        line_only[cname] = {"tp": tp, "fp": fp, "fn": fn,
                            **dict(zip(("precision", "recall", "f1"), prf(tp, fp, fn)))}
    summary["line_only"] = line_only

    # human known-category detection over all 40 audited contracts
    human_all = {}
    with (ROOT / "corpus" / "human_manifest.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            human_all[r["contract_id"]] = KNOWN_MAP[r["known_category"]]
    known = {}
    for cname, getter in configs.items():
        hit = 0; n = 0
        for cid, cat in human_all.items():
            if cid not in audit_meta:
                continue
            n += 1
            if any(f["category"] == cat for f in getter(cid)):
                hit += 1
        known[cname] = {"hit": hit, "contracts": n,
                        "class_recall": round(hit / n, 4) if n else None}
    summary["human_class_recall"] = known

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # tables
    with (OUT / "tables" / "config_metrics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["config", "tp", "fp", "fn", "precision", "recall", "f1",
                                       "mean_wall_s", "mean_usd", "usd_per_tp"])
        for c in ("static", "llm", "hybrid"):
            m = summary["configs"][c]
            w.writerow([c, m["tp"], m["fp"], m["fn"], m["precision"], m["recall"], m["f1"],
                        cost[c]["mean_wall_s"], cost[c]["mean_usd"], cost[c]["usd_per_tp"]])
    with (OUT / "tables" / "coverage_by_category.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["category", "static_coverage", "llm_coverage", "hybrid_coverage",
                                       "labels"])
        for cat in CATS:
            row = [cat]
            for c in ("static", "llm", "hybrid"):
                row.append(summary["categories"][c][cat]["coverage"])
            row.append(sum(1 for r in gen_labels if r["category"] == cat))
            w.writerow(row)
    with (OUT / "tables" / "exploitability.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["group", "n", "E1", "E2", "E3", "exploitable_ratio", "debt"])
        for k, v in summary["exploitability"]["generated"].items():
            w.writerow([f"generated/{k}", v["n"], v["E1"], v["E2"], v["E3"], v["exploitable_ratio"], v["debt"]])
        v = summary["exploitability"]["human"]["all"]
        w.writerow(["human/all", v["n"], v["E1"], v["E2"], v["E3"], v["exploitable_ratio"], v["debt"]])

    print(json.dumps({k: summary[k] for k in ("configs", "by_corpus", "cost", "agreement", "human_class_recall")},
                     indent=2))


if __name__ == "__main__":
    main()
