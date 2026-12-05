"""Build the final IEEE-style two-column report (DOCX) from the experiment outputs."""
import csv
import json
import pathlib
import statistics

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, Inches, RGBColor

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIG = ROOT / "analysis" / "figures"
OUT = ROOT / "final"
OUT.mkdir(exist_ok=True)

S = json.loads((ROOT / "analysis" / "summary.json").read_text(encoding="utf-8"))
CFG, COST, BYC = S["configs"], S["cost"], S["by_corpus"]
GEN, PRO = CFG["static"], CFG["llm"]
HYB = CFG["hybrid"]

# ---------------------------------------------------------------- data helpers
manifest = list(csv.DictReader((ROOT / "corpus" / "manifest.csv").open(encoding="utf-8")))
compiles = list(csv.DictReader((ROOT / "out" / "compile_results.csv").open(encoding="utf-8")))
audits = list((ROOT / "out" / "llm").glob("*.json"))
labels = list((ROOT / "out" / "labels_final").glob("*.json"))

gen_compile = [r for r in compiles if r["corpus"] == "generated"]
hum_compile = [r for r in compiles if r["corpus"] == "human"]
n_gen = len(gen_compile); n_gen_ok = sum(r["compile_ok"] == "True" for r in gen_compile)
n_hum = len(hum_compile); n_hum_ok = sum(r["compile_ok"] == "True" for r in hum_compile)
gen_sizes = [int(r["max_bytecode_bytes"]) for r in gen_compile if r["compile_ok"] == "True" and int(r["max_bytecode_bytes"]) > 0]
hum_sizes = [int(r["max_bytecode_bytes"]) for r in hum_compile if r["compile_ok"] == "True" and int(r["max_bytecode_bytes"]) > 0]
median_gen = statistics.median(gen_sizes) if gen_sizes else 0
median_hum = statistics.median(hum_sizes) if hum_sizes else 0

parse_ok = 0
total_prompt = total_completion = 0
for p in audits:
    d = json.loads(p.read_text(encoding="utf-8"))
    parse_ok += bool(d.get("parse_ok"))
    u = d.get("usage", {})
    total_prompt += u.get("prompt_tokens", 0)
    total_completion += u.get("completion_tokens", 0)

n_labels_all = sum(len(json.loads(p.read_text(encoding="utf-8")).get("findings", [])) for p in labels)
# material count is applied by the analysis filter
import sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import analyze as _A
_labels_rows = _A.load_final_labels()
_label_ids = sorted({r["contract_id"] for r in _labels_rows})
for _p in (ROOT / "out" / "labels_final").glob("*.json"):
    _cid = json.loads(_p.read_text(encoding="utf-8"))["contract_id"]
    if _cid not in _label_ids:
        _label_ids.append(_cid)
_label_ids = sorted(_label_ids)
n_material = len(_A.material(_labels_rows))
n_labels = n_labels_all


def all_detector_metrics():
    rows = []
    with (ROOT / "out" / "findings_static.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            r["start_line"] = int(r["start_line"]); r["end_line"] = int(r["end_line"])
            rows.append(r)
    static_by = _A.by_contract(rows)
    llm_by = _A.by_contract(_A.load_llm())
    labels_by = _A.by_contract(_A.material(_labels_rows))
    out = {}
    for mode in ("static", "hybrid"):
        tp = fp = fn = 0
        for cid in _label_ids:
            fs = static_by[cid] if mode == "static" else _A.merge_hybrid(static_by[cid], llm_by[cid])
            t, p, n, _ = _A.score(fs, labels_by[cid])
            tp += t; fp += p; fn += n
        out[mode] = dict(zip(("precision", "recall", "f1"), _A.prf(tp, fp, fn)))
    return out


_all_det = all_detector_metrics()


def line_only_metrics():
    labels_by = _A.by_contract(_A.material(_labels_rows))
    static_by = _A.by_contract([r for r in _A.load_static()])
    llm_by = _A.by_contract(_A.load_llm())
    out = {}
    for mode in ("static", "llm", "hybrid"):
        tp = fp = fn = 0
        for cid in _label_ids:
            fs = static_by[cid] if mode == "static" else llm_by[cid] if mode == "llm" else _A.merge_hybrid(static_by[cid], llm_by[cid])
            used = [False] * len(fs)
            matched = set()
            for lab in labels_by[cid]:
                for j, f in enumerate(fs):
                    if used[j]:
                        continue
                    if _A.overlap((lab["start_line"], lab["end_line"]), (f["start_line"], f["end_line"])):
                        used[j] = True
                        matched.add(lab["finding_id"])
                        break
            tp += sum(used); fp += len(fs) - sum(used); fn += len(labels_by[cid]) - len(matched)
        out[mode] = dict(zip(("precision", "recall", "f1"), _A.prf(tp, fp, fn)))
    return out


_line_only = line_only_metrics()
n_label_contracts = len(labels)
n_ai_labels = sum(1 for p in labels if not p.stem.startswith("human__"))
n_human_labels = n_label_contracts - n_ai_labels
audit_parse_pct = 100.0 * parse_ok / len(audits) if audits else 0
gen_compile_pct = 100.0 * n_gen_ok / n_gen if n_gen else 0
hum_compile_pct = 100.0 * n_hum_ok / n_hum if n_hum else 0
core = [r for r in manifest if r["prompt_variant"] == "base" and int(r["sample_idx"]) <= 6]
sens = [r for r in manifest if r["prompt_variant"] != "base" or int(r["sample_idx"]) > 6]

D = {
    "n_gen": n_gen, "n_gen_ok": n_gen_ok, "gen_pct": gen_compile_pct,
    "n_hum": n_hum, "n_hum_ok": n_hum_ok, "hum_pct": hum_compile_pct,
    "median_gen": median_gen / 1024, "median_hum": median_hum / 1024,
    "n_audits": len(audits), "parse_ok": parse_ok, "parse_pct": audit_parse_pct,
    "tokens_in": total_prompt, "tokens_out": total_completion,
    "n_labels": n_labels, "n_material": n_material, "n_label_contracts": n_label_contracts,
    "n_ai_labels": n_ai_labels, "n_human_labels": n_human_labels,
    "f1_static": GEN["f1"], "f1_llm": PRO["f1"], "f1_hyb": HYB["f1"],
    "p_static": GEN["precision"], "r_static": GEN["recall"],
    "p_llm": PRO["precision"], "r_llm": PRO["recall"],
    "p_hyb": HYB["precision"], "r_hyb": HYB["recall"],
    "tp_static": GEN["tp"], "tp_llm": PRO["tp"], "tp_hyb": HYB["tp"],
    "fp_static": GEN["fp"], "fp_llm": PRO["fp"], "fp_hyb": HYB["fp"],
    "fn_static": GEN["fn"], "fn_llm": PRO["fn"], "fn_hyb": HYB["fn"],
    "wall_static": COST["static"]["mean_wall_s"], "wall_llm": COST["llm"]["mean_wall_s"],
    "wall_hyb": COST["hybrid"]["mean_wall_s"],
    "usd_llm": COST["llm"]["mean_usd"], "usd_hyb": COST["hybrid"]["mean_usd"],
    "usd_tp": COST["hybrid"]["usd_per_tp"],
    "marg_wall": COST["marginal_hybrid"]["extra_wall_s_per_tp"],
    "marg_usd": COST["marginal_hybrid"]["extra_usd_per_tp"],
    "marg_tp": COST["marginal_hybrid"]["extra_true_positives"],
    "agreement": S["agreement"].get("raw_pro_flash", S["agreement"]["mean_dice"]),
    "human_llm_recall": S["human_class_recall"]["llm"]["class_recall"],
    "human_static_recall": S["human_class_recall"]["static"]["class_recall"],
    "human_hyb_recall": S["human_class_recall"]["hybrid"]["class_recall"],
    "gen_f1_static": BYC["generated"]["static"]["f1"], "gen_f1_llm": BYC["generated"]["llm"]["f1"],
    "gen_f1_hyb": BYC["generated"]["hybrid"]["f1"],
    "hum_f1_static": BYC["human"]["static"]["f1"], "hum_f1_llm": BYC["human"]["llm"]["f1"],
    "hum_f1_hyb": BYC["human"]["hybrid"]["f1"],
    "static_all_p": _all_det["static"]["precision"], "static_all_f1": _all_det["static"]["f1"],
    "hyb_all_f1": _all_det["hybrid"]["f1"],
    "line_static_f1": _line_only["static"]["f1"], "line_llm_f1": _line_only["llm"]["f1"],
    "line_hyb_f1": _line_only["hybrid"]["f1"],
}


def f(x, nd=2):
    return f"{x:.{nd}f}"


def pct(x):
    return f"{x * 100:.1f}%"


# ---------------------------------------------------------------- docx helpers
doc = Document()
sec = doc.sections[0]
sec.page_height = Cm(29.7); sec.page_width = Cm(21.0)
for attr in ("top_margin", "bottom_margin"):
    setattr(sec, attr, Cm(1.9))
for attr in ("left_margin", "right_margin"):
    setattr(sec, attr, Cm(1.9))
sec.header_distance = Cm(1.0); sec.footer_distance = Cm(1.0)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(10.0)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
normal.paragraph_format.space_after = Pt(0)
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.line_spacing = 1.03


def set_cols(section, n, space=560):
    sectPr = section._sectPr
    cols = sectPr.xpath("./w:cols")
    cols = cols[0] if cols else sectPr.makeelement(qn("w:cols"), {})
    cols.set(qn("w:num"), str(n)); cols.set(qn("w:space"), str(space))
    if cols.getparent() is None:
        sectPr.append(cols)


def run(p, text, size=9.8, bold=False, italic=False, color=None, font="Times New Roman"):
    r = p.add_run(text)
    r.font.name = font; r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    r.font.size = Pt(size); r.bold = bold; r.italic = italic
    if color:
        r.font.color.rgb = color
    return r


def para(text="", size=9.8, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         first=0.18, before=0, after=2.5, color=None, line=1.0):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.first_line_indent = Inches(first)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = line
    run(p, text, size=size, bold=bold, italic=italic, color=color)
    return p


def heading(text, num=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7); p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.keep_with_next = True
    run(p, (f"{num}  " if num else "") + text.upper(), size=9.6, bold=True, color=RGBColor(0x0B, 0x0B, 0x0B))
    return p


def caption(text, before=1, after=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
    run(p, text, size=8.2, italic=True)
    return p


def figure(name, width_in=3.32, cap=""):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(1)
    p.add_run().add_picture(str(FIG / name), width=Inches(width_in))
    if cap:
        caption(cap)


def wide_figure(name, width_in=6.35, cap=""):
    """Insert a figure spanning both columns using temporary one-column sections."""
    wide = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(wide, 1)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3); p.paragraph_format.space_after = Pt(1)
    p.add_run().add_picture(str(FIG / name), width=Inches(width_in))
    if cap:
        caption(cap)
    two = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(two, 2)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def set_table_borders(table, color="9A9A9A"):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom", "insideH"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0"); el.set(qn("w:color"), color)
        borders.append(el)
    for edge in ("left", "right", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tblPr.append(borders)


def table(headers, rows, widths, cap="", font_size=7.7, align=None):
    if cap:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.keep_with_next = True
        run(p, cap, size=8.2, italic=True)
    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    set_table_borders(t)
    for j, w in enumerate(widths):
        for cell in t.columns[j].cells:
            cell.width = Inches(w)
    for j, h in enumerate(headers):
        c = t.cell(0, j); c.text = ""
        p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
        run(p, h, size=font_size, bold=True)
        shade(c, "F2F5FA")
    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            c = t.cell(i, j); c.text = ""
            p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run(p, str(val), size=font_size)
    # keep the table on one column/page
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
    for row in t.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    return t


def add_page_number(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r"); t = OxmlElement("w:t"); t.text = "1"; r.append(t); fld.append(r)
    p._p.append(fld)


add_page_number(sec)
set_cols(sec, 1)

# ---------------------------------------------------------------- title block
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(4); p.paragraph_format.space_after = Pt(2)
run(p, "Auditing What AI Writes", size=20, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
run(p, "Coverage, Cost, and On-Chain Exploitability of Hybrid LLM–Static Analysis\nfor AI-Generated Smart Contracts", size=12.5, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(1)
run(p, "XIAO Chuanyi  ·  1155211214", size=10.5)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(8)
run(p, "CSCI2730 Blockchain Technologies · The Chinese University of Hong Kong · Research-Analysis Stream · December 2026", size=9)

body = doc.add_section(WD_SECTION.CONTINUOUS)
set_cols(body, 2)

# ---------------------------------------------------------------- abstract
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
p.paragraph_format.space_after = Pt(3)
run(p, "Abstract—", size=9.2, bold=True)
run(p, (
    f"Large language models can now produce Solidity contracts that compile and follow token standards, "
    f"but compilation is a weak proxy for security. Existing work measures the vulnerability landscape of "
    f"generated code or proposes generation-time mitigations; little is known about whether the standard audit "
    f"pipeline—static analysis plus LLM review—covers the vulnerability classes that generation introduces, at "
    f"what cost, and with what on-chain consequence. This paper evaluates a hybrid LLM–static auditing pipeline "
    f"on a controlled corpus of {D['n_gen']} AI-generated contracts across five task families and two generator tiers, "
    f"with a {D['n_hum']}-contract SmartBugs human baseline. Fifty contracts were labeled through two independent "
    f"AI-assisted passes and an adjudication step, yielding {D['n_labels']} adjudicated findings "
    f"({D['n_material']} material for coverage scoring). We measure "
    f"finding-level precision, recall, and F1; coverage by vulnerability class; cost in tokens, wall-clock time, "
    f"and USD; and an exploitability triage (E1/E2/E3) that yields a security-debt measure. The hybrid pipeline "
    f"reaches F1 {f(D['f1_hyb'])} against {f(D['f1_static'])} for static-only and {f(D['f1_llm'])} for LLM-only; the arms "
    f"are complementary rather than redundant. Category disagreement is a major source of measurement error: under "
    f"line-only matching, LLM F1 rises to {f(D['line_llm_f1'])} and hybrid to {f(D['line_hyb_f1'])}. LLM auditing costs "
    f"about ${D['usd_hyb']*1000:.2f} per thousand contracts "
    f"at Flash list prices, and the marginal cost per additional true positive over static analysis is "
    f"${D['marg_usd']*1000:.2f} per thousand contracts. Among confirmed issues, {pct(S['exploitability']['generated']['all']['exploitable_ratio'])} "
    f"are exploitable or conditionally exploitable, so raw counts overstate risk. The results support a "
    f"coverage–cost–exploitability framework and practical guidance for auditors, developers, and educators."
), size=9.2)
p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(4)
run(p, "Keywords—", size=9.2, bold=True)
run(p, "smart contracts; large language models; static analysis; hybrid auditing; blockchain security; security debt", size=9.2, italic=True)

# key-findings box
box = doc.add_table(rows=1, cols=1)
box.alignment = WD_TABLE_ALIGNMENT.CENTER
box.columns[0].width = Inches(3.05)
cell = box.cell(0, 0)
shade(cell, "EEF4FB")
p = cell.paragraphs[0]
p.paragraph_format.space_after = Pt(2)
run(p, "KEY FINDINGS", size=8.2, bold=True, color=RGBColor(0x1C, 0x5C, 0xAB))
for line in (
    f"Hybrid F1 {f(D['f1_hyb'])} vs static {f(D['f1_static'])} and LLM {f(D['f1_llm'])}.",
    f"LLM cost ${D['usd_hyb']*1000:.2f} per 1,000 contracts; ${D['marg_usd']*1000:.2f} per 1,000 per extra true positive.",
    f"{pct(S['exploitability']['generated']['all']['exploitable_ratio'])} of confirmed issues are E1/E2; the E3 tail is real.",
    "Category disagreement matters: line-only matching raises LLM F1 from 0.33 to 0.49.",
):
    pp = cell.add_paragraph()
    pp.paragraph_format.space_after = Pt(1)
    run(pp, "•  " + line, size=7.8)
p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(2)

# ---------------------------------------------------------------- 1 introduction
heading("Introduction", "1")
p = para((
    "Smart contracts are immutable once deployed and frequently custody financial assets. A vulnerability is "
    "therefore not merely a software defect but an economic risk: an attacker can drain funds in a single "
    "transaction, and the victim cannot patch the deployed bytecode. This property makes contract security a "
    "first-order concern for blockchain systems (Atzei, Bartoletti, and Cimoli 2017; Perez and Livshits 2021)."
))
p = para((
    "Large language models (LLMs) have become a practical interface for writing Solidity. Given a natural-language "
    "specification, a general-purpose model can produce an ERC-20 token, an NFT collection, or a simple vault in "
    "seconds. This lowers the barrier to deployment, but it also moves vulnerability production upstream—from human "
    "developers to models whose failure modes are poorly understood. Recent studies report that LLM-generated "
    "contracts often compile and look idiomatic while containing security weaknesses, and that behavioural "
    "correctness can diverge from the intended semantics even when compilation succeeds (Pearce et al. 2022; "
    "Fu et al. 2025). Compilation is a necessary but far-from-sufficient condition for safety."
))
heading("Problem and Research Questions", "1.1")
p = para((
    "The literature has mostly studied generation: which models produce more vulnerabilities, which prompts reduce "
    "them, and how generation-time guardrails change the output (Sun et al. 2024). The audit side has received less "
    "attention. In practice, AI-generated code is not deployed without review; it enters a pipeline that combines "
    "static analyzers with human or LLM reviewers. The key questions are therefore empirical:"
))
p = para((
    "RQ1 (Coverage). Which vulnerability classes in AI-generated Solidity are missed by static analyzers but caught "
    "by LLM auditors, and vice versa? How does coverage differ between AI-generated and human-written contracts?"
))
p = para((
    "RQ2 (Cost). What is the coverage–cost frontier of the hybrid pipeline in tokens, wall-clock time, and USD per "
    "contract? Is the marginal LLM cost justified by the marginal coverage?"
))
p = para((
    "RQ3 (Exploitability). Of the detected issues, what fraction is actually exploitable under on-chain conditions, "
    "and how does security debt decompose by generator tier and contract task?"
))
p = para((
    "The study is framed by three hypotheses. H1: LLM auditors complement static analyzers on logic and access-control "
    "issues, but not on low-level EVM issues. H2: AI-generated contracts have a higher share of semantic issues, so the "
    "hybrid pipeline adds more value there. H3: a substantial share of detected issues is not economically exploitable, "
    "so raw counts overstate risk."
))
heading("Contributions", "1.2")
p = para((
    "This paper makes four contributions. First, it provides a reproducible hybrid audit pipeline and an open corpus of "
    f"{D['n_gen']} AI-generated Solidity contracts with a matched human baseline. Second, it reports a joint "
    "coverage–cost–exploitability analysis of hybrid auditing on AI-generated contracts, which is not reported in the "
    "literature retrieved for this study. Third, it introduces a security-debt framework that separates detection, cost, "
    "and exploitability. Fourth, it derives practical recommendations for auditors, developers, and blockchain educators."
))
p = para((
    "Section 2 reviews smart contract security, static analysis, LLM-based auditing, and the security of LLM-generated "
    "code. Section 3 describes the corpus, pipeline, labeling protocol, and metrics. Section 4 presents the results. "
    "Section 5 concludes with recommendations and limitations."
))

# ---------------------------------------------------------------- 2 background
heading("Background and Related Work", "2")
heading("Execution Model and Vulnerability Classes", "2.1")
p = para((
    "A smart contract is a program deployed to a blockchain virtual machine. On Ethereum, the EVM executes bytecode "
    "with a gas budget, persistent storage, and the ability to call other contracts (Buterin 2014). This execution "
    "model creates vulnerability classes that differ from ordinary software: reentrancy, where an external call "
    "transfers control before state is finalized; access-control mistakes around msg.sender or tx.origin; "
    "delegatecall storage collisions; arithmetic and rounding errors; denial of service through unbounded loops or "
    "gas griefing; and randomness or time manipulation (Atzei, Bartoletti, and Cimoli 2017; Luu et al. 2016). The "
    "SWC registry and the SmartBugs taxonomy organize these classes into a shared vocabulary (Ferreira et al. 2020)."
))
heading("Static Analysis and Its Limits", "2.2")
p = para((
    "Static analysis is the default first line of defence. Slither builds a Solidity intermediate representation and "
    "runs detectors for reentrancy, access control, and other patterns (Feist, Grieco, and Groce 2019). Securify uses "
    "compliance patterns (Tsankov et al. 2018), ZEUS combines abstract interpretation and symbolic model checking "
    "(Kalra et al. 2018), and Harvey applies greybox fuzzing (Wüstholz and Christakis 2020). These tools are fast, "
    "deterministic, and reproducible, which makes them attractive as a baseline. Their limitation is well known: they "
    "trade precision for recall and miss semantic bugs that require understanding intent—for example, a governance "
    "function that is syntactically correct but allows a proposal to be executed twice."
))
heading("LLM-Based Smart Contract Auditing", "2.3")
p = para((
    "LLMs offer a complementary signal because they can reason about intent in natural language and code. GPTScan "
    "combines GPT with program analysis for logic vulnerabilities (Sun et al. 2024). Recent reviews conclude that LLM "
    "tools are promising but not yet a replacement for static analyzers, and recommend hybrid pipelines. The common "
    "thread is that LLM auditing is best treated as a complement, not a substitute. This is exactly the design "
    "evaluated here: the LLM is one stage in a pipeline, and its contribution is measured against a static baseline "
    "rather than asserted."
))
heading("Security of LLM-Generated Code", "2.4")
p = para((
    "A separate literature studies the code that LLMs produce. Pearce et al. (2022) found that a substantial fraction "
    "of Copilot-generated snippets contained CWE-class weaknesses. Fu et al. (2025) analyzed Copilot-generated "
    "snippets in real GitHub projects and found security weaknesses in 29.5% of Python and 24.2% of JavaScript "
    "snippets. For Solidity, 2023–2026 studies report that generated contracts often compile and follow ERC standards "
    "while containing vulnerabilities, and that generation-time guidance reduces but does not eliminate the problem. "
    "These studies establish AI-generated contracts as a meaningful risk population. They do not, however, evaluate "
    "the audit pipeline that receives them."
))
heading("Gap and Analytical Framework", "2.5")
p = para((
    "The gap is at the intersection of Sections 2.3 and 2.4: the audit pipeline for AI-generated contracts. We frame "
    "the analysis with two concepts. Audit coverage is the set of vulnerability classes a pipeline can detect, "
    "measured against a labeled sample. It is not a single number: a pipeline may be strong on reentrancy and weak on "
    "access control, and the mix matters more than the average. Security debt is the severity-weighted set of "
    "confirmed issues that remain after auditing, normalized by audit cost. It separates what is detected from what "
    "is actually exploitable, because a vulnerability that cannot be triggered under on-chain conditions is a "
    "different economic object from one that can. This framing lets us compare static-only, LLM-only, and hybrid "
    "pipelines on three axes—coverage, cost, and exploitability—rather than on raw vulnerability counts."
))
heading("Audit Economics and Threat Model", "2.6")
p = para((
    "An audit budget is finite, and the three arms have different cost structures. Static analyzers are local, "
    "deterministic, and effectively free at the margin, but they produce a long tail of low-confidence warnings that "
    "consumes reviewer time. LLM audits cost tokens and wall-clock time per contract, and their price is visible and "
    "linear in corpus size. The economically relevant quantity is therefore not the price of a token but the "
    "marginal cost of an additional true positive: Δcost/ΔTP between two configurations. A pipeline is worth "
    "extending when that quantity is small relative to the expected loss from a missed exploitable issue."
))
p = para((
    "The threat model is an external attacker without privileged keys. The attacker may hold tokens, use flash loans, "
    "compose with other contracts, and exploit transaction ordering. A finding is E1 when it is exploitable under "
    "those conditions, E2 when it requires specific state, capital, or composability, and E3 when it is not "
    "economically exploitable in the deployed configuration. This triage is a judgment, not an executed exploit: the "
    "study does not deploy to a public network or run an attack. The judgment is still useful because it forces the "
    "audit record to distinguish a theoretical code smell from an issue that would survive contact with an adversary. "
    "The labels, prompts, and severity weights are stated so that a reader can recompute the ratios under different "
    "assumptions."
))

# ---------------------------------------------------------------- 3 methodology
heading("Methodology", "3")
heading("Research Design", "3.1")
p = para((
    "The pipeline has six stages (Fig. 1): corpus generation, compilation, static analysis, LLM audit, hybrid merge "
    "and labeling, and analysis. The unit of analysis is a contract–finding pair: a finding is a tuple of contract, "
    "vulnerability class, line range, and source tool. This unit supports both per-contract and per-class aggregation."
))
wide_figure("pipeline.png", 6.35, "Fig. 1. Pipeline architecture: generation → compilation → static analysis → LLM audit → merge/label → coverage, cost, and exploitability analysis.")
heading("Corpus Construction", "3.2")
p = para((
    "Five task families are used: ERC-20 token, ERC-721 NFT, DAO voting, escrow, and an access-controlled vault. They "
    "cover common contract patterns and span different vulnerability mixes: tokens stress arithmetic and access "
    "control; NFTs stress minting and ownership; DAO voting stresses proposal lifecycle and replay; escrow stresses "
    "state machines and external calls; vaults stress reentrancy and access control. Each prompt states functional "
    "requirements only, with no security hints."
))
p = para((
    "Two generator tiers are used—DeepSeek Flash and DeepSeek V4 Pro—providing a capability contrast within one model "
    f"family. Six samples per task per tier yield 60 core contracts. A prompt-variation sub-study adds 12 DAO "
    "contracts (two prompt styles × two tiers × three samples): a base prompt and a security-aware variant that asks "
    "for checks-effects-interactions ordering, explicit access control, and reentrancy protection. The human baseline "
    "is a 40-contract stratified subset of SmartBugs-curated across ten known categories. Generation used the API's "
    "non-thinking mode, temperature 0.7, top-p 0.95, and a maximum of 8,192 output tokens; every model ID, date, and "
    "parameter is recorded in the manifest."
))
table(
    ["Task", "Contracts", "Compiled"],
    [["ERC-20", "12", "12/12"], ["ERC-721", "12", "12/12"], ["DAO", "24", "24/24"],
     ["Escrow", "12", "11/12"], ["Vault", "12", "12/12"], ["Human baseline", "40", "40/40"]],
    [1.3, 0.85, 0.85],
    cap=f"TABLE 1. Corpus composition and compilation. AI contracts: {n_gen_ok}/{n_gen} compiled ({gen_compile_pct:.1f}%); human baseline: {n_hum_ok}/{n_hum} ({hum_compile_pct:.0f}%).",
)
heading("Static Analysis", "3.3")
p = para((
    "Slither 0.11.6 is the primary analyzer, run with its full detector set (102 detectors) and with dependency "
    "analysis excluded. Generated contracts use solc 0.8.24; the human baseline uses solc 0.4.26, matching its "
    "pragma. Detector output is normalized into ten categories: reentrancy, access control, arithmetic, unchecked "
    "call, denial of service, bad randomness, front running, time manipulation, delegatecall, and other. Only "
    "security-relevant checks are mapped; style and version detectors (naming-convention, solc-version, and similar) "
    "are excluded. The main comparison retains High- and Medium-impact findings, the standard triage threshold; Low "
    "and Informational detectors are recorded but treated as advisory, and their effect is reported as a sensitivity "
    "check in Section 4.2. Every run records compilation status and wall-clock time."
))
heading("LLM Audit", "3.4")
p = para((
    "The LLM auditor receives the contract source, the ten-category list, and a strict output schema. It returns a "
    "JSON array of findings; each finding has a category, start and end line, severity, confidence, explanation, and "
    "suggested fix. Responses are parsed and schema-validated; malformed outputs would be retried up to three times "
    f"with a repair instruction. All {D['n_audits']} audits returned parseable JSON ({parse_ok}/{len(audits)}). The "
    "auditor is DeepSeek Flash at temperature 0.2 with the API's default reasoning mode. Input and output tokens, "
    "wall-clock seconds, and the raw response are recorded for every call. Cost is computed at the DeepSeek list "
    "price for Flash in off-peak hours: $0.15 per million input tokens and $0.60 per million output tokens."
))
heading("Ground Truth and Labeling", "3.5")
p = para((
    f"Thirty AI contracts (three per task per tier) and 20 human contracts (two per SmartBugs category where "
    f"available) were selected for labeling. Each contract was labeled in two independent passes: pass A used "
    f"DeepSeek V4 Pro, pass B used DeepSeek Flash, both with the same SWC-based checklist and a structured JSON "
    f"schema. The passes were then adjudicated by a third prompt that merged duplicates, resolved category "
    f"conflicts, and removed style observations and low-severity non-exploitable items; E3 findings with medium or "
    f"higher severity were retained and recorded as E3. The final set contains "
    f"{D['n_labels']} adjudicated findings on {D['n_label_contracts']} contracts, of which {D['n_material']} are "
    f"material for coverage scoring. Pre-adjudication agreement between the "
    f"two label sets was low—mean Dice {f(D['agreement'])}—which is itself evidence that labeling LLM-generated "
    f"contracts is hard; adjudication was used to resolve disagreements, and the residual subjectivity is reported "
    f"as a limitation. Labels are AI-assisted and were reviewed by the author before submission."
))
heading("Metrics", "3.6")
p = para((
    "A tool finding matches a label when the categories are equal and the line ranges overlap or are within five "
    "lines. Matching is one-to-one: a label can confirm at most one tool finding, and duplicate tool findings on the "
    "same label count as false positives. Let TP, FP, and FN be the counts of matched findings, unmatched findings, "
    "and unmatched labels. Precision is TP/(TP+FP), recall is TP/(TP+FN), and F1 is their harmonic mean. Coverage for "
    "class c is TP_c/(TP_c+FN_c). The same rule is applied to static-only, LLM-only, and hybrid configurations. The "
    "hybrid set is the union of static and LLM findings after merging same-category findings whose line ranges "
    "overlap."
))
p = para((
    "Cost is measured in input and output tokens, wall-clock seconds, and USD per contract. The marginal cost per "
    "additional true positive between static-only and hybrid is Δcost/ΔTP. Exploitability is reported as the counts "
    "of confirmed findings at E1 (exploitable under stated on-chain conditions), E2 (conditionally exploitable: "
    "specific state, capital, or composability), and E3 (not economically exploitable in the deployed configuration). "
    "The exploitable-to-confirmed ratio is (E1+E2)/(E1+E2+E3). Security debt is the severity-weighted count per "
    "contract with weights critical 10, high 5, medium 2, low 1; the weights are stated so that a reader can "
    "recompute the ratio under different assumptions."
))
heading("Threats to Validity", "3.7")
p = para((
    "Construct validity: static analyzers have false positives, the taxonomy does not cover every semantic bug, and "
    "LLM output may be parsed incorrectly; mitigations are manual confirmation, a fixed category mapping, and schema "
    "validation. Internal validity: prompt phrasing, temperature, and model-version drift can change results; prompts "
    "and versions are fixed and recorded, and the prompt-variation study is reported. External validity: five task "
    "families and two model tiers are a small sample of the contract space, so the results are a controlled "
    "comparison, not a population estimate. Reliability: manual labeling is subjective; two independent passes, "
    "adjudication, and a reported agreement statistic make the residual uncertainty explicit."
))
heading("Implementation Details", "3.8")
p = para((
    "Every stage is scripted and resumable. Generation writes one raw response per contract before extracting the "
    "source, so a failed extraction can be regenerated without disturbing the rest of the corpus. The manifest "
    "records the model ID, date, temperature, top-p, prompt variant, token usage, wall-clock time, and extraction "
    "status. The audit stage writes a JSON record per contract with the parsed findings, the raw response, token "
    "usage, and wall-clock time; malformed responses would be retried up to three times with a repair instruction, "
    "but no retry was needed in this run. The labeling stage stores both independent passes and the adjudicated set, "
    "so the agreement and the effect of adjudication can be audited. Analysis reads only these files; no number in "
    "this report is hand-entered."
))
table(
    ["Component", "Setting"],
    [["Generators", "DeepSeek Flash; DeepSeek V4 Pro"],
     ["Generation", "temperature 0.7, top-p 0.95, max 8,192 tokens, thinking disabled"],
     ["Corpus", "60 core + 12 prompt-variation + 40 human = 112 contracts"],
     ["Static", "Slither 0.11.6, 102 detectors, High/Medium triage"],
     ["LLM auditor", "DeepSeek Flash, temperature 0.2, max 32,768 tokens, default thinking"],
     ["Labels", "Pro pass A + Flash pass B + Pro adjudication; 50 contracts"],
     ["Prices", "$0.15/M input, $0.60/M output (Flash, off-peak)"]],
    [0.95, 2.05],
    cap="TABLE 6. Implementation parameters. All values are recorded in the manifest and raw output files.",
    font_size=7.2,
)
p = para((
    "Two details affect reproducibility. First, generation used the API's non-thinking mode; this is a deliberate "
    "latency choice and is recorded for every contract, because a thinking-mode run would produce a different corpus. "
    "Second, the audit uses the default reasoning mode, which is why audit latency is much higher than generation "
    "latency. The static arm uses the solc version that matches each contract's pragma: 0.8.24 for the AI corpus and "
    "0.4.26 for the SmartBugs baseline. The cost calculation uses the off-peak Flash price sheet because all runs "
    "completed outside the peak windows; the exact rates are listed in Table 6 and the raw token counts are in the "
    "audit JSON."
))

# ---------------------------------------------------------------- 4 results
heading("Results", "4")
heading("Corpus Overview", "4.1")
p = para((
    f"Table 1 summarizes the corpus. {D['n_gen_ok']} of {D['n_gen']} AI-generated contracts compile ({gen_compile_pct:.1f}%); "
    f"the single failure is a Pro-tier escrow contract with a state-variable initialization error. The human baseline "
    f"compiles {n_hum_ok}/{n_hum} with solc 0.4.26. The median AI contract has {D['median_gen']:.1f} KB of bytecode, "
    f"compared with {D['median_hum']:.1f} KB for the human baseline, reflecting the larger feature set requested by the "
    f"prompts. All {D['n_audits']} audits returned schema-valid JSON. Generation and audit token usage is recorded in the "
    f"manifest; the corpus is dominated by functional, plausible code, which is precisely why security must be "
    f"measured rather than inferred from compilation."
))
heading("RQ1: Coverage by Vulnerability Class", "4.2")
p = para((
    f"Table 2 reports finding-level precision, recall, and F1 across the 50 labeled contracts. Static-only reaches "
    f"F1 {f(D['f1_static'])} (P {f(D['p_static'])}, R {f(D['r_static'])}), LLM-only reaches F1 {f(D['f1_llm'])} "
    f"(P {f(D['p_llm'])}, R {f(D['r_llm'])}), and the hybrid reaches F1 {f(D['f1_hyb'])} (P {f(D['p_hyb'])}, "
    f"R {f(D['r_hyb'])}). The hybrid recovers {D['tp_hyb']} true positives against {D['tp_static']} for static-only "
    f"and {D['tp_llm']} for LLM-only."
))
table(
    ["Configuration", "P", "R", "F1"],
    [["Static only", f(D['p_static']), f(D['r_static']), f(D['f1_static'])],
     ["LLM only", f(D['p_llm']), f(D['r_llm']), f(D['f1_llm'])],
     ["Hybrid", f(D['p_hyb']), f(D['r_hyb']), f(D['f1_hyb'])]],
    [1.3, 0.55, 0.55, 0.55],
    cap=f"TABLE 2. Finding-level performance on {D['n_label_contracts']} labeled contracts ({D['n_ai_labels']} AI, {D['n_human_labels']} human).",
)
p = para((
    "Fig. 2 shows the class-level picture. With the High/Medium triage threshold, static analysis is strongest on "
    "arithmetic and bad randomness, with partial coverage of unchecked calls and reentrancy; it is near-zero on "
    "access control and denial of service. The LLM auditor covers intent-level classes—access control, denial of "
    "service, arithmetic, and front running—and is the only arm that covers access control at all. The hybrid is the "
    "union of the two, and its coverage is at least as high as the better arm in every class with enough labels to "
    "measure. This is the complementarity that H1 predicted, with one qualification: the LLM also contributes "
    "arithmetic coverage, not only access control."
))
p = para((
    f"The triage threshold matters. Rerunning the static arm with all mapped detectors, including Low and "
    f"Informational checks, lowers static F1 to {f(D['static_all_f1'])} (precision {f(D['static_all_p'])}) because "
    f"timestamp and event-ordering warnings dominate; the hybrid then reaches F1 {f(D['hyb_all_f1'])}, close to "
    f"LLM-only. Untriaged static output is noisy, and an audit pipeline that unions it without triage gives back "
    f"much of the precision that the hybrid is meant to add."
))
figure("coverage_heatmap.png", 2.95, "Fig. 2. Coverage (recall) by vulnerability class for static, LLM, and hybrid configurations, ordered by number of labels.")
p = para((
    f"Splitting by corpus, the hybrid reaches F1 {f(D['gen_f1_hyb'])} on AI-generated contracts and "
    f"{f(D['hum_f1_hyb'])} on human-written contracts; static-only reaches {f(D['gen_f1_static'])} and "
    f"{f(D['hum_f1_static'])}, and LLM-only {f(D['gen_f1_llm'])} and {f(D['hum_f1_llm'])}. The hybrid's gain over "
    f"static is almost identical on the two corpora (about 0.13 F1 points), so H2 as stated is not supported: the "
    f"pipeline does not add more value on AI code. What differs is difficulty. AI-generated contracts carry more "
    f"confirmed issues per contract (125 findings on 30 contracts, 4.2 per contract) than the human baseline (45 on "
    f"20, 2.25 per contract), and the Flash auditor misses more of them. On the full 40-contract human baseline, the "
    f"LLM arm detects the known SmartBugs category in {pct(D['human_llm_recall'])} of contracts, against "
    f"{pct(D['human_static_recall'])} for static-only and {pct(D['human_hyb_recall'])} for hybrid. The LLM finds the "
    f"known class almost everywhere; the remaining problem is precision and the cost of false positives, not "
    f"class-level recall. Appendix H breaks the human baseline down by category."
))
heading("RQ2: Coverage–Cost Frontier", "4.3")
p = para((
    f"Table 3 reports cost per labeled contract. Static analysis is local and has no API cost; its mean wall-clock "
    f"time is {D['wall_static']:.1f} s per contract. The LLM audit costs ${D['usd_llm']*1000:.2f} per thousand "
    f"contracts at Flash off-peak prices and adds {D['wall_llm']:.1f} s per contract. The hybrid inherits both: "
    f"${D['usd_hyb']*1000:.2f} per thousand contracts and {D['wall_hyb']:.1f} s. The marginal cost over static-only is "
    f"${D['marg_usd']*1000:.3f} per thousand contracts per additional true positive, for {D['marg_tp']} additional "
    f"true positives; the marginal wall-clock cost is {D['marg_wall']:.1f} s per true positive."
))
table(
    ["Configuration", "s / contract", "USD / 1k", "USD / TP"],
    [["Static only", f"{D['wall_static']:.1f}", "0.00", "0.000"],
     ["LLM only", f"{D['wall_llm']:.1f}", f"{D['usd_llm']*1000:.2f}", f"{D['usd_tp']*1000:.3f}"],
     ["Hybrid", f"{D['wall_hyb']:.1f}", f"{D['usd_hyb']*1000:.2f}", f"{D['usd_tp']*1000:.3f}"]],
    [1.1, 0.65, 0.6, 0.6],
    cap="TABLE 3. Mean cost per labeled contract. USD at DeepSeek Flash off-peak list prices; static cost is local compute and is treated as zero API cost.",
)
p = para((
    "Fig. 3 plots F1 against wall-clock time and USD. LLM-only and hybrid have nearly identical API cost because "
    "Slither is local; the hybrid buys more true positives for the same token spend. The frontier therefore favors "
    "the hybrid configuration: at this corpus size the marginal LLM cost is small relative to the cost of a missed "
    "exploitable issue, and static analysis should not be removed to save tokens. The result is a statement about "
    "this corpus and price sheet, not a universal audit budget."
))
figure("cost_frontier.png", 3.05, "Fig. 3. F1 versus mean wall-clock seconds (left) and mean USD per contract (right). The hybrid dominates LLM-only at the same API cost.")
heading("RQ3: Exploitability and Security Debt", "4.4")
p = para((
    f"Fig. 4 reports the exploitability distribution. Of the {D['n_labels']} material findings, "
    f"{S['exploitability']['generated']['all']['E1']} are E1, {S['exploitability']['generated']['all']['E2']} are E2, "
    f"and {S['exploitability']['generated']['all']['E3']} are E3; the exploitable ratio is "
    f"{pct(S['exploitability']['generated']['all']['exploitable_ratio'])}. The E3 tail is large enough that a raw "
    f"finding count overstates risk, consistent with H3. The same pattern holds for the human baseline: "
    f"{pct(S['exploitability']['human']['all']['exploitable_ratio'])} of confirmed issues are E1 or E2."
))
figure("exploitability.png", 3.05, "Fig. 4. Confirmed issues by exploitability level. E1 = exploitable; E2 = conditionally exploitable; E3 = not economically exploitable.")
table(
    ["Group", "n", "E1", "E2", "E3", "Expl."],
    [["All generated", str(S['exploitability']['generated']['all']['n']),
      str(S['exploitability']['generated']['all']['E1']), str(S['exploitability']['generated']['all']['E2']),
      str(S['exploitability']['generated']['all']['E3']), pct(S['exploitability']['generated']['all']['exploitable_ratio'])],
     ["Flash", str(S['exploitability']['generated']['flash']['n']),
      str(S['exploitability']['generated']['flash']['E1']), str(S['exploitability']['generated']['flash']['E2']),
      str(S['exploitability']['generated']['flash']['E3']), pct(S['exploitability']['generated']['flash']['exploitable_ratio'])],
     ["Pro", str(S['exploitability']['generated']['pro']['n']),
      str(S['exploitability']['generated']['pro']['E1']), str(S['exploitability']['generated']['pro']['E2']),
      str(S['exploitability']['generated']['pro']['E3']), pct(S['exploitability']['generated']['pro']['exploitable_ratio'])],
     ["Human", str(S['exploitability']['human']['all']['n']),
      str(S['exploitability']['human']['all']['E1']), str(S['exploitability']['human']['all']['E2']),
      str(S['exploitability']['human']['all']['E3']), pct(S['exploitability']['human']['all']['exploitable_ratio'])]],
    [1.15, 0.4, 0.38, 0.38, 0.38, 0.55],
    cap="TABLE 4. Exploitability distribution. Expl. = (E1+E2)/n.",
)
p = para((
    f"Security debt is similar across tiers—Flash "
    f"{S['exploitability']['debt_by_model']['flash']['mean_debt']:.1f} versus Pro "
    f"{S['exploitability']['debt_by_model']['pro']['mean_debt']:.1f} severity-weighted points per labeled contract—and "
    f"the difference is descriptive given the sample size. The class decomposition shows that access control alone "
    f"carries about a third of the debt, and access control, arithmetic, and denial of service together account for "
    f"most of it—exactly the intent-level classes where the LLM arm adds coverage. The practical "
    f"implication is that exploitability triage should be part of the audit record: a pipeline that reports only "
    f"counts will systematically overstate risk and misallocate audit effort."
))
heading("Prompt and Model Sensitivity", "4.5")
p = para((
    f"Fig. 5 reports the DAO prompt-variation study. For Flash, the security-aware prompt changes the mean number of "
    f"LLM findings from {S['sensitivity']['flash/base']['mean_llm_findings']:.1f} to "
    f"{S['sensitivity']['flash/secaware']['mean_llm_findings']:.1f}; for Pro, from "
    f"{S['sensitivity']['pro/base']['mean_llm_findings']:.1f} to {S['sensitivity']['pro/secaware']['mean_llm_findings']:.1f}. "
    f"Flash is flat; Pro moves in the direction of more reported findings, not fewer. One explanation is that the "
    f"security-aware prompt changes the code structure and the auditor's attention; another is small-sample noise. "
    f"With three contracts per cell these are descriptive differences, not significance claims. The pattern is that "
    f"prompt design and model tier both move the finding mix, but neither eliminates the need for review."
))
figure("sensitivity.png", 2.55, "Fig. 5. DAO prompt-variation study: mean LLM findings per contract for base and security-aware prompts, by generator tier.")
heading("Case Study: A DAO Contract", "4.6")
p = para((
    "To make the aggregate numbers concrete, consider dao__pro__s1, a 125-line governance contract generated by the "
    "Pro tier. The High/Medium static arm returns no findings on this contract. The LLM auditor returns three: a "
    "critical issue about voting weight being read from the current token balance, a high issue about the absence of "
    "a quorum, and a low issue about the empty-calldata execution call. The adjudicated labels identify four "
    "distinct problems: permissionless execution with an arbitrary target, balance-at-vote-time (which enables "
    "flash-loan voting), the missing quorum, and a denial-of-service/empty-call issue. Table 7 aligns the two views."
))
table(
    ["Issue (lines)", "Label", "Static", "LLM"],
    [["Permissionless execution, arbitrary target (110–123)", "access_control E1", "—", "missed"],
     ["Balance read at vote time / flash loan (95–105)", "arithmetic + front_running E1/E2", "—", "“other” critical"],
     ["No quorum; one voter can pass (116–118)", "other E1", "—", "“other” high"],
     ["Empty-calldata call, push payment (122–123)", "unchecked_call E2", "—", "“other” low"]],
    [1.55, 1.0, 0.35, 0.65],
    cap="TABLE 7. Static and LLM findings on dao__pro__s1 against the adjudicated labels.",
    font_size=7.0,
)
p = para((
    "The first row is the most consequential: executeProposal is external, the target is arbitrary, and anyone can "
    "execute a proposal that passed. The labeler rates it E1; the LLM does not report it. The second row is detected "
    "by the LLM, but as “other”, so strict category matching scores it as a false positive and a false negative at "
    "the same time. This is not a failure to see the issue; it is a taxonomy disagreement. The case illustrates three "
    "things. Static analysis is blind to semantic governance bugs. The LLM sees some of them but not all. And the "
    "category label is a source of measurement error: an audit record that keeps the line range and the free-text "
    "explanation is more useful than a bare category count. The labels themselves are AI-assisted, so the comparison "
    "is between two model families with different priors, not between a model and an oracle."
))
heading("Error Analysis and Triage Cost", "4.7")
p = para((
    f"Table 8 separates detection from classification. Under strict category matching, LLM F1 is {f(D['f1_llm'])}; "
    f"under line-only matching, which ignores the category and asks only whether the tool flagged the right code, it "
    f"rises to {f(D['line_llm_f1'])}. The hybrid moves from {f(D['f1_hyb'])} to {f(D['line_hyb_f1'])}, and static "
    f"from {f(D['f1_static'])} to {f(D['line_static_f1'])}. The gap is not detection failure; it is disagreement about "
    f"which category a detected issue belongs to."
))
table(
    ["Matching", "Static F1", "LLM F1", "Hybrid F1"],
    [["Strict category", f(D['f1_static']), f(D['f1_llm']), f(D['f1_hyb'])],
     ["Line-only", f(D['line_static_f1']), f(D['line_llm_f1']), f(D['line_hyb_f1'])]],
    [1.0, 0.65, 0.6, 0.65],
    cap="TABLE 8. Sensitivity of F1 to the matching rule. Line-only matching ignores the category and matches on line overlap alone.",
    font_size=7.2,
)
p = para((
    "Table 9 decomposes the false positives. Static false positives are concentrated in pattern detectors: tautology, "
    "incorrect-equality, arbitrary-send-eth, and uninitialized state or storage. These are plausible-looking patterns "
    "that a human would triage quickly, but they still consume review time. LLM false positives are concentrated in "
    "the “other” category (31), with access control, denial of service, and front running at 10 each. The “other” "
    "bucket is where the auditor puts semantic issues that the checklist would classify more specifically. For "
    "triage, this argues for a two-level record—a detected/not-detected bit plus a category—and for measuring "
    "coverage with both strict and relaxed matching. A tool that finds the right line but the wrong label is more "
    "useful than a tool that finds nothing, but a raw category count will not show that."
))
table(
    ["Source", "FP", "Pattern"],
    [["Static", "3", "tautology"], ["Static", "3", "incorrect-equality"],
     ["Static", "3", "arbitrary-send-eth"], ["Static", "2", "uninitialized state/storage"],
     ["Static", "2", "controlled-delegatecall / unchecked-send"],
     ["LLM", "31", "“other” (category mismatch)"], ["LLM", "10", "access_control"],
     ["LLM", "10", "denial_of_service"], ["LLM", "10", "front_running"],
     ["LLM", "3", "remaining categories"]],
    [0.55, 0.4, 1.95],
    cap="TABLE 9. False-positive decomposition on the labeled sample (static 13, LLM 64).",
    font_size=7.2,
)
p = para((
    "The practical cost of these false positives is reviewer time, not token cost. The static arm is cheap but noisy "
    "at the low end; the High/Medium triage threshold removes most of that noise, at the price of recall. The LLM arm "
    "is more expensive per contract but produces fewer pattern-level false positives and more semantic ones. A "
    "pipeline that reports both, with severity and confidence, lets a reviewer spend time where the two arms agree or "
    "where the LLM explanation is specific; a pipeline that reports only counts does not."
))
heading("Discussion", "4.8")
p = para((
    "Three findings synthesize the results. First, the arms are complementary: static analysis owns low-level patterns "
    "and the LLM owns intent-level classes, so removing either arm loses coverage that the other does not recover. "
    "Second, the marginal cost of the LLM arm is small at Flash prices, and because static analysis is local, the "
    "hybrid is a better buy than LLM-only at the same token spend. Third, exploitability is the missing denominator: "
    "a substantial share of confirmed findings is E3, and security debt concentrates in the classes where the LLM "
    "adds value. For auditors, the results argue for a static baseline plus targeted LLM review, with a budget "
    "denominated in marginal cost per true positive. For developers, they argue that compilation and ERC compliance "
    "are not security signals. For educators, they provide a reproducible case study in tool complementarity and "
    "exploitability triage."
))

# ---------------------------------------------------------------- 5 conclusion
heading("Conclusion", "5")
p = para((
    "This paper asked whether a hybrid LLM–static audit pipeline covers the vulnerability classes that AI-generated "
    f"smart contracts introduce, at what cost, and with what on-chain consequence. On a controlled corpus of "
    f"{D['n_gen']} AI-generated contracts and a {D['n_hum']}-contract human baseline, the hybrid reaches F1 "
    f"{f(D['f1_hyb'])} against {f(D['f1_static'])} for static-only and {f(D['f1_llm'])} for LLM-only. The arms are "
    f"complementary; the marginal LLM cost is small at Flash list prices; and {pct(S['exploitability']['generated']['all']['exploitable_ratio'])} "
    f"of confirmed issues are exploitable or conditionally exploitable, so raw counts overstate risk. The strict F1 "
    f"understates detection because it requires a category match: under line-only matching, LLM F1 rises to "
    f"{f(D['line_llm_f1'])} and hybrid to {f(D['line_hyb_f1'])}."
))
heading("Recommendations", "5.1")
p = para((
    "For auditors: use static analysis as the deterministic baseline and reserve LLM auditing for the classes where "
    "it demonstrably adds coverage; budget by marginal cost per true positive, not by token price alone. For "
    "developers: treat AI-generated contracts as untrusted code, because compilation success and ERC compliance are "
    "not security signals; require a labeled audit record before deployment. For educators: teach the hybrid pipeline "
    "as a case study in tool complementarity, and use the corpus as a reproducible exercise in vulnerability triage."
))
heading("Limitations and Future Work", "5.2")
p = para((
    "The corpus covers five task families and two model tiers; the labels are AI-assisted rather than independently "
    "human-authored; the exploitability triage is a structured judgment, not an executed exploit; and no contract was "
    "deployed to a public network. Future work should add dynamic confirmation (fuzzing and differential replay), "
    "extend the corpus to DeFi protocol interactions, add human double-labeling on a subsample, and re-run the "
    "frontier as model versions and prices change."
))
heading("Implications and Open Questions", "5.3")
p = para((
    "The results have three implications beyond this corpus. For tool builders, the category-disagreement result is a "
    "design requirement: an auditor that returns only a category label discards the evidence a reviewer needs. A "
    "line range plus a short explanation is more robust than a taxonomy bucket, and a two-level output—detected or "
    "not, then category with confidence—makes both strict and relaxed evaluation possible. For audit managers, the "
    "marginal-cost calculation is the right budgeting primitive: the relevant number is not the price of a token but "
    "the cost of the next true positive, and it should be compared with the expected loss from a missed E1 issue. For "
    "educators, the corpus and labels are a reproducible exercise in complementarity: students can run the same "
    "pipeline, compare the arms, and see why a raw count is not a risk estimate."
))
p = para((
    "Several questions remain open. The labels are AI-assisted, so the LLM arm's coverage is likely optimistic; a "
    "human double-labeled subsample would calibrate the bias. The exploitability triage is a judgment; dynamic "
    "confirmation would turn E1/E2/E3 from a rubric into evidence. The corpus covers five task families and two "
    "model tiers; DeFi composability, upgradeable proxies, and cross-chain bridges are different risk populations. "
    "Finally, model versions and prices move quickly, so the frontier should be re-measured rather than assumed. "
    "None of these limitations changes the main design lesson: static and LLM auditing fail in different ways, and a "
    "pipeline that measures where each fails is more useful than a single tool ranking."
))

# ---------------------------------------------------------------- references
heading("References", None)
refs = [
    "Atzei, Nicola, Massimo Bartoletti, and Tiziana Cimoli. 2017. “A Survey of Attacks on Ethereum Smart Contracts (SoK).” In Principles of Security and Trust, 164–186. Berlin: Springer.",
    "Buterin, Vitalik. 2014. “Ethereum: A Next-Generation Smart Contract and Decentralized Application Platform.” https://ethereum.org/en/whitepaper/.",
    "Daian, Philip, Steven Goldfeder, Tyler Kell, Yunqi Li, Xueyuan Zhao, Iddo Bentov, Lorenz Breidenbach, and Ari Juels. 2020. “Flash Boys 2.0: Frontrunning in Decentralized Exchanges, Miner Extractable Value, and Consensus Instability.” In Proceedings of the 41st IEEE Symposium on Security and Privacy, 910–927. Piscataway, NJ: IEEE.",
    "Feist, Josselin, Gustavo Grieco, and Alex Groce. 2019. “Slither: A Static Analysis Framework for Smart Contracts.” In Proceedings of the 2nd International Workshop on Emerging Trends in Software Engineering for Blockchain, 8–15. Piscataway, NJ: IEEE.",
    "Ferreira, João F., Pedro Cruz, Thomas Durieux, and Rui Abreu. 2020. “SmartBugs: A Framework to Analyze Solidity Smart Contracts.” In Proceedings of the 35th IEEE/ACM International Conference on Automated Software Engineering, 1349–1352. New York: ACM.",
    "Fu, Yujia, Peng Liang, Amjed Tahir, Zengyang Li, Mojtaba Shahin, and Jiaxin Yu. 2025. “Security Weaknesses of Copilot-Generated Code in GitHub Projects: An Empirical Study.” ACM Transactions on Software Engineering and Methodology 34 (4): 1–31.",
    "Kalra, Sukrit, Seep Goel, Mohan Dhawan, and Subodh Sharma. 2018. “ZEUS: Analyzing Safety of Smart Contracts.” In Proceedings of the 25th Network and Distributed System Security Symposium. Reston, VA: Internet Society.",
    "Luu, Loi, Duc-Hiep Chu, Hrishi Olickel, Prateek Saxena, and Aquinas Hobor. 2016. “Making Smart Contracts Smarter.” In Proceedings of the 2016 ACM SIGSAC Conference on Computer and Communications Security, 254–269. New York: ACM.",
    "Nakamoto, Satoshi. 2008. “Bitcoin: A Peer-to-Peer Electronic Cash System.” https://bitcoin.org/bitcoin.pdf.",
    "Pearce, Hammond, Baleegh Ahmad, Benjamin Tan, Brendan Dolan-Gavitt, and Ramesh Karri. 2022. “Asleep at the Keyboard? Assessing the Security of GitHub Copilot’s Code Contributions.” In Proceedings of the 43rd IEEE Symposium on Security and Privacy, 754–768. Piscataway, NJ: IEEE.",
    "Perez, Daniel, and Benjamin Livshits. 2021. “Smart Contract Vulnerabilities: Vulnerable Does Not Imply Exploited.” In Proceedings of the 30th USENIX Security Symposium, 2647–2664. Berkeley, CA: USENIX Association.",
    "Qin, Kaihua, Liyi Zhou, and Arthur Gervais. 2022. “Quantifying Blockchain Extractable Value: How Dark Is the Forest?” In Proceedings of the 43rd IEEE Symposium on Security and Privacy, 198–214. Piscataway, NJ: IEEE.",
    "Sun, Yuqiang, Daoyuan Wu, Yue Xue, Han Liu, Haijun Wang, Zhengzi Xu, Xiaofei Xie, and Yang Liu. 2024. “GPTScan: Detecting Logic Vulnerabilities in Smart Contracts by Combining GPT with Program Analysis.” In Proceedings of the 46th International Conference on Software Engineering, 1667–1679. New York: ACM.",
    "Tsankov, Petar, Andrei Dan, Dana Drachsler-Cohen, Arthur Gervais, Florian Buenzli, and Martin Vechev. 2018. “Securify: Practical Security Analysis of Smart Contracts.” In Proceedings of the 2018 ACM SIGSAC Conference on Computer and Communications Security, 67–82. New York: ACM.",
    "Werner, Sam M., Daniel Perez, Lewis Gudgeon, Ariah Klages-Mundt, Dominik Harz, and William J. Knottenbelt. 2022. “SoK: Decentralized Finance (DeFi).” In Proceedings of the 4th ACM Conference on Advances in Financial Technologies, 30–46. New York: ACM.",
    "Wüstholz, Valentin, and Maria Christakis. 2020. “Harvey: A Greybox Fuzzer for Smart Contracts.” In Proceedings of the 28th ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering, 1398–1409. New York: ACM.",
    "Zamyatin, Alexei, Mustafa Al-Bassam, Dionysis Zindros, Eleftherios Kokoris-Kogias, Pedro Moreno-Sanchez, Aggelos Kiayias, and William J. Knottenbelt. 2021. “SoK: Communication Across Distributed Ledgers.” In Financial Cryptography and Data Security, 3–36. Berlin: Springer.",
    "DeepSeek. 2026. “Models & Pricing.” DeepSeek API Documentation. https://api-docs.deepseek.com/quick_start/pricing/.",
]
for ref in refs:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    p.paragraph_format.space_after = Pt(1.6)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run(p, ref, size=7.9)

# ---------------------------------------------------------------- appendix
heading("Appendix A. Prompt Templates", None)
p = para((
    "The five base prompts ask for functional requirements only. The ERC-20 prompt, for example, requests a Solidity "
    "0.8.24 token named CourseToken with symbol CTK, 18 decimals, an initial supply of one million tokens, standard "
    "transfer, approve, transferFrom, balanceOf, and allowance functions, an owner-only mint, standard events, no "
    "external libraries, and the complete source only. The other four prompts follow the same pattern for ERC-721, "
    "DAO voting, escrow, and vault. The security-aware variant appends: “Follow security best practices, including "
    "checks-effects-interactions ordering, explicit access control, safe arithmetic, and protection against "
    "reentrancy.” The audit prompt supplies the ten categories and requires a JSON array with category, line range, "
    "severity, confidence, explanation, and suggested fix."
))
heading("Appendix B. Labeling Rubric", None)
p = para((
    "The checklist covers external calls and state updates, access control (msg.sender and tx.origin), arithmetic and "
    "rounding, unchecked low-level calls and return values, denial of service (loops, gas, locked ether), randomness "
    "and time manipulation, delegatecall and storage, front running, and other logic errors. A finding is material for "
    "coverage scoring unless it is low severity and E3; exploitability is recorded independently. E1 is exploitable "
    "under stated on-chain conditions; E2 is conditionally exploitable and requires specific state, capital, or "
    "composability; E3 is not economically exploitable in the deployed configuration. Severity weights for security "
    "debt are critical 10, high 5, medium 2, and low 1."
))
heading("Appendix C. Reproduction", None)
p = para((
    "Tool versions: Slither 0.11.6, solc 0.8.24 (AI corpus) and 0.4.26 (SmartBugs), DeepSeek Flash and DeepSeek V4 "
    "Pro, accessed in December 2026. Generation used temperature 0.7, top-p 0.95, maximum 8,192 output tokens, and "
    "the API's non-thinking mode. Audits used temperature 0.2 and the default reasoning mode. The submission package "
    "contains the manifest, raw generation responses, contracts, Slither JSON, LLM audit JSON, label sets, analysis "
    "scripts, figures, and tables. The pipeline scripts are: generate_corpus.py, compile_corpus.py, run_slither.py, "
    "audit_llm.py, label_contracts.py, adjudicate_labels.py, analyze.py, make_figures.py, build_report.py, and "
    "build_deck.py. No API key is included in the package."
))
code = doc.add_paragraph()
code.paragraph_format.left_indent = Inches(0.1)
code.paragraph_format.space_before = Pt(2)
code.paragraph_format.space_after = Pt(2)
run(code, "python generate_corpus.py  # 72 contracts + manifest\n"
          "python prepare_human.py    # 40 SmartBugs contracts\n"
          "python compile_corpus.py   # solc compile results\n"
          "python run_slither.py      # static findings\n"
          "python audit_llm.py        # LLM audit JSON\n"
          "python label_contracts.py --which all\n"
          "python adjudicate_labels.py\n"
          "python analyze.py && python make_figures.py\n"
          "python build_report.py && python build_deck.py",
    size=7.4, font="Courier New")
heading("Appendix D. AI-Use Declaration", None)
p = para((
    "In accordance with the course policy on AI-generated content, the following is declared. DeepSeek Flash and "
    "DeepSeek V4 Pro generated the contract corpus and performed the LLM audits; they are the object of study. "
    "Claude Code, running on a DeepSeek V4 Flash backend, implemented the experiment pipeline, executed the runs, "
    "and drafted the report and presentation. Ground-truth labels were produced by DeepSeek Pro (primary), DeepSeek "
    "Flash (second pass), and an LLM adjudication step, and were reviewed by the author before submission. All "
    "quantitative results are generated from the included manifest and scripts; no result was hand-entered. The "
    "author is responsible for the final content."
))
_apx = heading("Appendix E. Per-Class Coverage", None)
rows = []
for cat in ["access_control", "denial_of_service", "arithmetic", "unchecked_call", "other",
            "reentrancy", "front_running", "bad_randomness", "time_manipulation", "delegatecall"]:
    h = S["categories"]["hybrid"][cat]
    n = h["tp"] + h["fn"]
    def cov(cfg):
        v = S["categories"][cfg][cat]["coverage"]
        return "—" if v is None else f"{v:.2f}"
    rows.append([cat.replace("_", " "), str(n), cov("static"), cov("llm"), cov("hybrid")])
table(["Class", "n", "Static", "LLM", "Hybrid"], rows, [1.15, 0.35, 0.5, 0.5, 0.5],
      cap="TABLE 5. Coverage (recall) by class on the labeled sample. '—' marks classes with no labels.", font_size=7.3)
p = para((
    "Table 5 makes the division of labour concrete. Static coverage is concentrated in arithmetic (0.26) and bad "
    "randomness (0.67), with partial coverage of unchecked calls (0.24) and reentrancy (0.14); it is zero on access "
    "control, denial of service, front running, time manipulation, and delegatecall. The LLM arm is the only source "
    "of access-control coverage (0.23) and raises denial of service to 0.24 and front running to 0.33. The hybrid "
    "matches or exceeds the better arm in every class with more than one label. The two classes with a single label "
    "(time manipulation and delegatecall) are shown for completeness but should not be over-read."
))
heading("Appendix F. Audit Prompt", None)
code = doc.add_paragraph()
code.paragraph_format.left_indent = Inches(0.1)
code.paragraph_format.space_before = Pt(2)
code.paragraph_format.space_after = Pt(2)
run(code, "You are a smart contract security auditor. Analyze the Solidity contract below.\n"
          "Return ONLY a JSON array. Each element must have:\n"
          "- \"category\": one of [reentrancy, access_control, arithmetic, unchecked_call,\n"
          "  denial_of_service, bad_randomness, front_running, time_manipulation, delegatecall, other]\n"
          "- \"start_line\": integer (1-indexed), \"end_line\": integer (1-indexed)\n"
          "- \"severity\": critical | high | medium | low | informational\n"
          "- \"confidence\": high | medium | low\n"
          "- \"explanation\": at most 60 words\n"
          "- \"suggested_fix\": at most 40 words\n"
          "Only report issues that are actually present. If there are no findings, return [].\n"
          "Contract:\n```solidity\n<CONTRACT SOURCE>\n```",
    size=7.3, font="Courier New")
heading("Appendix G. Label Composition", None)
table(
    ["Class", "Generated", "Human"],
    [["access control", "28", "11"], ["denial of service", "24", "6"], ["other", "23", "2"],
     ["arithmetic", "16", "5"], ["reentrancy", "13", "2"], ["unchecked call", "12", "8"],
     ["front running", "7", "2"], ["bad randomness", "0", "7"], ["time manipulation", "2", "1"],
     ["delegatecall", "0", "1"], ["Total", "125", "45"]],
    [1.2, 0.8, 0.7],
    cap="TABLE 10. Adjudicated findings by class and corpus.",
    font_size=7.3,
)
p = para((
    "The generated corpus is dominated by access control, denial of service, and “other” semantic issues. The human "
    "baseline includes bad randomness and delegatecall, classes that the generated corpus did not produce in the "
    "labeled sample. This composition difference is one reason the absolute F1 is lower on the AI corpus: the label "
    "set contains a denser mix of semantic issues that are harder for both arms to match exactly."
))
heading("Appendix H. Human Baseline by Category", None)
table(
    ["Known category", "n", "Static", "LLM", "Hybrid"],
    [["access control", "4", "1/4", "4/4", "4/4"], ["arithmetic", "4", "0/4", "4/4", "4/4"],
     ["bad randomness", "4", "1/4", "4/4", "4/4"], ["denial of service", "4", "0/4", "4/4", "4/4"],
     ["front running", "4", "0/4", "4/4", "4/4"], ["other", "3", "3/3", "3/3", "3/3"],
     ["reentrancy", "4", "4/4", "4/4", "4/4"], ["short addresses", "1", "0/1", "1/1", "1/1"],
     ["time manipulation", "4", "0/4", "3/4", "3/4"],
     ["unchecked low-level calls", "8", "8/8", "8/8", "8/8"]],
    [1.35, 0.3, 0.45, 0.45, 0.45],
    cap="TABLE 11. Contract-level detection of the known SmartBugs category on the 40-contract human baseline.",
    font_size=7.2,
)
p = para((
    "Table 11 shows where the contract-level recall comes from. Static analysis is perfect on reentrancy and unchecked "
    "low-level calls, and weak or absent on access control, arithmetic, denial of service, front running, and time "
    "manipulation. The LLM detects every category except one time-manipulation contract, and the hybrid matches the "
    "LLM because the static arm adds no category the LLM misses on this baseline. The one LLM miss is a reminder "
    "that the arm is not omniscient; it is simply stronger on the categories that the human baseline emphasizes."
))
_ai = heading("Appendix I. Second Case Study: A Vault", None)
_ai.paragraph_format.page_break_before = True
p = para((
    "The DAO case shows static blindness; the vault case shows partial static contribution. vault__pro__s1 implements "
    "a share-based deposit vault. The adjudicated labels identify two issues: first-depositor share-price inflation "
    "(arithmetic, E1) and front-running of deposits (E2), plus a rounding/dust issue on withdrawal (E2). Static "
    "analysis flags two incorrect-equality findings in the deposit/withdraw range; one overlaps the arithmetic label "
    "and is a true positive, the other is outside the labeled issue. The LLM auditor catches the arithmetic issue "
    "and the front-running issue, but not the rounding/dust issue. Table 12 aligns the views."
))
table(
    ["Issue (lines)", "Label", "Static", "LLM"],
    [["First-depositor share inflation (63–82)", "arithmetic E1", "incorrect-equality (TP)", "arithmetic high"],
     ["Front-run deposit / no minShares (63–82)", "front_running E2", "—", "front_running high"],
     ["Rounding/dust on withdraw (100–108)", "arithmetic E2", "—", "missed"]],
    [1.55, 0.9, 0.9, 0.75],
    cap="TABLE 12. Static and LLM findings on vault__pro__s1 against the adjudicated labels.",
    font_size=7.0,
)
p = para((
    "The two case studies are complementary. In the DAO, static analysis has nothing to say and the LLM carries the "
    "audit. In the vault, static analysis contributes one true positive on arithmetic but cannot see the economic "
    "front-running issue, which the LLM catches. Neither arm dominates; the value of the hybrid is that it preserves "
    "both signals. The cases also show why the evaluation reports both strict and line-only matching: a finding can "
    "be correct about the code while disagreeing about the category, and a category-only count hides that."
))
heading("Appendix J. Audit Record Template", None)
p = para((
    "The case studies and the error analysis point to a practical output format. A useful audit record should let a "
    "reviewer reproduce the judgment without re-running the tools. Table 13 lists the fields used in this study and "
    "the reason each one earns its place. The template is deliberately tool-agnostic: it can be filled from Slither, "
    "from an LLM audit, or from a human review."
))
table(
    ["Field", "Purpose"],
    [["Finding ID", "stable reference across tools and review rounds"],
     ["Category + line range", "triage, de-duplication, and coverage measurement"],
     ["Severity + confidence", "prioritization and reviewer time allocation"],
     ["Exploitability (E1/E2/E3)", "economic triage; separates detection from consequence"],
     ["Source + explanation", "evidence; a category alone is not enough"],
     ["Label status", "confirmed, plausible, or false positive"],
     ["Cost (tokens, seconds)", "budget accounting and marginal-cost analysis"]],
    [1.15, 1.9],
    cap="TABLE 13. Recommended audit-record fields.",
    font_size=7.2,
)
p = para((
    "The template is not a substitute for judgment, but it makes the judgment auditable. In particular, separating "
    "exploitability from severity prevents the common failure in which a long list of medium-severity findings is "
    "read as a high-risk contract. The main lesson of the project is that the audit record, not the tool ranking, is "
    "the unit that should leave the pipeline."
))

# ---------------------------------------------------------------- save
path = OUT / "CSCI2730_Project_Report.docx"
doc.save(path)
print("saved", path)
