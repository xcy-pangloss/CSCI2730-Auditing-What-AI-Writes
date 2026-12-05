"""Build the CSCI2730 project presentation (PPTX) from analysis/summary.json."""
import json
import pathlib

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIG = ROOT / "analysis" / "figures"
OUT = ROOT / "final"
OUT.mkdir(exist_ok=True)

S = json.loads((ROOT / "analysis" / "summary.json").read_text(encoding="utf-8"))
CFG, COST, BYC = S["configs"], S["cost"], S["by_corpus"]

NAVY = RGBColor(0x0E, 0x1B, 0x2A)
BLUE = RGBColor(0x2A, 0x78, 0xD6)
ORANGE = RGBColor(0xEB, 0x68, 0x34)
AQUA = RGBColor(0x1B, 0xAF, 0x7A)
INK = RGBColor(0x0B, 0x0B, 0x0B)
INK2 = RGBColor(0x52, 0x51, 0x4E)
MUTED = RGBColor(0x89, 0x87, 0x81)
LIGHT = RGBColor(0xF4, 0xF7, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HAIR = RGBColor(0xE1, 0xE0, 0xD9)

FONT = "Segoe UI"
W, H = 13.333, 7.5

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


def fmt(x, nd=2):
    return f"{x:.{nd}f}"


def add_text(slide, x, y, w, h, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, font=FONT, line_spacing=1.05):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = font
    return box


def add_bullets(slide, x, y, w, h, items, size=17, color=INK, spacing=10, bullet_color=BLUE):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(spacing)
        p.line_spacing = 1.08
        rb = p.add_run()
        rb.text = "•  "
        rb.font.size = Pt(size)
        rb.font.color.rgb = bullet_color
        rb.font.name = FONT
        if isinstance(item, tuple):
            head, rest = item
            rh = p.add_run(); rh.text = head
            rh.font.size = Pt(size); rh.font.bold = True; rh.font.color.rgb = color; rh.font.name = FONT
            rr = p.add_run(); rr.text = rest
            rr.font.size = Pt(size); rr.font.color.rgb = color; rr.font.name = FONT
        else:
            r = p.add_run(); r.text = item
            r.font.size = Pt(size); r.font.color.rgb = color; r.font.name = FONT
    return box


def rect(slide, x, y, w, h, fill, radius=False, line=None):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid(); shp.fill.fore_color.rgb = fill
    if line:
        shp.line.color.rgb = line; shp.line.width = Pt(0.75)
    else:
        shp.line.fill.background()
    if radius:
        shp.adjustments[0] = 0.06
    return shp


def footer(slide, n):
    add_text(slide, 0.65, 7.12, 8.5, 0.3, "CSCI2730 · Auditing What AI Writes · XIAO Chuanyi",
             size=10, color=MUTED)
    add_text(slide, 12.15, 7.12, 0.55, 0.3, f"{n:02d}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def header(slide, kicker, title):
    add_text(slide, 0.65, 0.42, 10.5, 0.3, kicker.upper(), size=11, color=BLUE, bold=True)
    add_text(slide, 0.65, 0.72, 12.0, 0.75, title, size=30, color=NAVY, bold=True)
    rect(slide, 0.65, 1.52, 0.9, 0.045, ORANGE)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def kpi(slide, x, y, w, value, label, color=BLUE, height=1.45):
    rect(slide, x, y, w, height, LIGHT, radius=True)
    add_text(slide, x + 0.22, y + 0.18, w - 0.44, 0.7, value, size=34, color=color, bold=True)
    add_text(slide, x + 0.22, y + 0.8, w - 0.44, 0.5, label, size=12.5, color=INK2)


def picture(slide, name, x, y, w, h=None):
    path = FIG / name
    if h:
        return slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))


# ---------------------------------------------------------------- slide 1
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, W, H, NAVY)
rect(s, 0.85, 5.05, 1.1, 0.05, ORANGE)
add_text(s, 0.85, 1.35, 11.4, 0.4, "CSCI2730 BLOCKCHAIN TECHNOLOGIES · PROJECT", size=14, color=RGBColor(0x9E, 0xC5, 0xF4), bold=True)
add_text(s, 0.85, 2.0, 11.6, 1.1, "Auditing What AI Writes", size=52, color=WHITE, bold=True)
add_text(s, 0.85, 3.2, 11.4, 1.4,
         "Coverage, cost, and on-chain exploitability of hybrid LLM–static analysis\nfor AI-generated smart contracts",
         size=22, color=RGBColor(0xD7, 0xE4, 0xF7), line_spacing=1.15)
add_text(s, 0.85, 5.35, 8.5, 0.4, "XIAO Chuanyi  ·  1155211214", size=18, color=WHITE, bold=True)
add_text(s, 0.85, 5.8, 8.5, 0.4, "Research-Analysis stream  ·  5 December 2026", size=14, color=RGBColor(0xB7, 0xD3, 0xF6))
add_text(s, 10.6, 6.55, 2.0, 0.4, "1 / 15", size=12, color=RGBColor(0x89, 0x87, 0x81), align=PP_ALIGN.RIGHT)
notes(s, "Good morning. I am XIAO Chuanyi. My project asks a practical question about blockchain security: when a large language model writes a smart contract, does the standard audit pipeline actually catch what the model got wrong? I study this with a controlled corpus, a hybrid Slither-plus-LLM pipeline, and an explicit exploitability triage. The talk is about seven minutes.")

# ---------------------------------------------------------------- slide 2
s = prs.slides.add_slide(BLANK)
header(s, "Motivation", "AI can write the contract. Can we audit it?")
add_bullets(s, 0.65, 1.95, 6.3, 4.3, [
    ("Compilation is a weak signal. ", "Generated Solidity often compiles and follows ERC standards while still containing security bugs."),
    ("Audit is the real bottleneck. ", "AI-written code enters a pipeline of static analyzers plus human or LLM reviewers."),
    ("The audit side is under-studied. ", "Most work measures generation quality; few studies measure whether the audit pipeline covers what generation introduces."),
    ("Risk is economic, not cosmetic. ", "A deployed contract cannot be patched; one missed issue can drain funds."),
], size=15.5, spacing=14)
kpi(s, 7.35, 1.95, 2.55, "72", "AI contracts\n60 core + 12 variation", BLUE)
kpi(s, 10.1, 1.95, 2.55, "40", "SmartBugs\nhuman baseline", AQUA)
kpi(s, 7.35, 3.6, 2.55, "50", "contracts labeled\ntwo passes + adjudication", ORANGE)
kpi(s, 10.1, 3.6, 2.55, "112", "LLM audits\nstrict JSON schema", NAVY)
add_text(s, 7.35, 5.45, 5.3, 0.9, "Research question: does the standard hybrid pipeline cover the vulnerability classes that LLM generation tends to produce — at what cost, and with what on-chain consequence?",
         size=13, color=INK2, line_spacing=1.15)
footer(s, 2)
notes(s, "LLMs now produce contracts that compile and look idiomatic. But compilation is not security. In practice these contracts are reviewed by a pipeline: static analysis plus an LLM or human reviewer. The audit side has received much less attention than generation. That is the gap. I generated 72 contracts with two DeepSeek tiers, added a 40-contract human baseline from SmartBugs, labeled 50 contracts, and ran 112 structured LLM audits.")

# ---------------------------------------------------------------- slide 3
s = prs.slides.add_slide(BLANK)
header(s, "Research questions", "Three questions, one framework")
cards = [
    ("RQ1", "Coverage", "Which vulnerability classes does static analysis miss that the LLM catches, and vice versa? How does coverage differ between AI-written and human-written contracts?", BLUE),
    ("RQ2", "Cost", "What is the coverage–cost frontier in tokens, wall-clock time, and USD? Is the marginal LLM cost justified by the marginal true positives?", ORANGE),
    ("RQ3", "Exploitability", "Of the confirmed issues, how many are actually exploitable on-chain? How does security debt decompose by generator tier and task?", AQUA),
]
x = 0.65
for tag, title, body, color in cards:
    rect(s, x, 2.0, 3.95, 3.75, LIGHT, radius=True)
    add_text(s, x + 0.28, 2.22, 1.5, 0.4, tag, size=14, color=color, bold=True)
    add_text(s, x + 0.28, 2.65, 3.4, 0.55, title, size=24, color=NAVY, bold=True)
    add_text(s, x + 0.28, 3.35, 3.4, 2.2, body, size=13.5, color=INK2, line_spacing=1.15)
    x += 4.12
add_text(s, 0.65, 6.05, 12.0, 0.55, "Hypotheses: the LLM complements static analysis on logic and access control; AI-generated code shifts the vulnerability mix; raw finding counts overstate risk.",
         size=11.5, color=MUTED, line_spacing=1.1)
footer(s, 3)
notes(s, "Three questions structure the study. RQ1 is coverage: which classes each arm misses. RQ2 is cost: the frontier between F1 and tokens, time, and dollars. RQ3 is exploitability: of the confirmed issues, how many actually matter on-chain. The framework separates detection, cost, and economic consequence instead of ranking tools on raw counts.")

# ---------------------------------------------------------------- slide 4
s = prs.slides.add_slide(BLANK)
header(s, "Method", "A six-stage hybrid pipeline")
picture(s, "pipeline.png", 0.65, 1.95, 12.0)
add_text(s, 0.65, 5.55, 12.0, 1.2, "Static arm: Slither 0.11.6, 102 detectors, security-relevant checks mapped to ten SWC-style classes.  LLM arm: DeepSeek Flash with a strict JSON schema (category, lines, severity, confidence, fix).  Hybrid: line-overlap merge and de-duplication.",
         size=12.5, color=INK2, line_spacing=1.15)
footer(s, 4)
notes(s, "The pipeline has six stages. Contracts are generated, compiled with solc 0.8.24, audited by Slither and by DeepSeek Flash, merged, labeled, and analyzed. Generation used the API's non-thinking mode for latency; the audit used the default mode. Every prompt, model ID, date, and tool version is recorded in the appendix.")

# ---------------------------------------------------------------- slide 5
s = prs.slides.add_slide(BLANK)
header(s, "Design", "A controlled corpus and a labeled sample")
add_bullets(s, 0.65, 1.95, 6.4, 4.6, [
    ("Generators. ", "DeepSeek Flash and DeepSeek V4 Pro; five task families: ERC-20, ERC-721, DAO voting, escrow, vault."),
    ("Core corpus. ", "2 tiers × 5 tasks × 6 samples = 60 contracts; plus 12 DAO prompt-variation contracts."),
    ("Human baseline. ", "40 contracts stratified from SmartBugs-curated across ten known categories."),
    ("Audits. ", "112 contracts through Slither and the LLM auditor; 100% schema-valid JSON."),
    ("Ground truth. ", "30 AI + 20 human contracts; two independent label passes, then adjudication."),
], size=14.5, spacing=12)
rect(s, 7.35, 1.95, 5.3, 4.35, LIGHT, radius=True)
add_text(s, 7.65, 2.18, 4.7, 0.4, "LABELING PROTOCOL", size=11, color=BLUE, bold=True)
add_bullets(s, 7.65, 2.7, 4.7, 3.4, [
    "Pass A: DeepSeek Pro with the SWC checklist.",
    "Pass B: DeepSeek Flash, independently.",
    "Adjudication: merge, resolve category conflicts, drop non-material items.",
    "Result: 126 material findings on 50 contracts.",
], size=13, spacing=10, bullet_color=ORANGE)
footer(s, 5)
notes(s, "Two generator tiers, five task families, six samples each, plus a twelve-contract prompt-variation study and a forty-contract SmartBugs baseline. For ground truth I used two independent label passes and an adjudication step. This is AI-assisted labeling with author review; I report that as a limitation rather than hiding it. The final set has 126 material findings on fifty contracts.")

# ---------------------------------------------------------------- slide 6
s = prs.slides.add_slide(BLANK)
header(s, "Corpus", "Generation is plausible; security is not assumed")
kpi(s, 0.65, 1.95, 3.0, "71/72", "AI contracts compile\n98.6%", BLUE)
kpi(s, 3.85, 1.95, 3.0, "40/40", "human baseline compiles\nSmartBugs, solc 0.4.26", AQUA)
kpi(s, 7.05, 1.95, 3.0, "7.1 KB", "median AI bytecode\nhuman baseline: 1.0 KB", ORANGE)
kpi(s, 10.25, 1.95, 2.4, "100%", "audit JSON\nschema-valid", NAVY)
rows = [("Task", "Flash", "Pro", "Compile"), ("ERC-20", "6", "6", "12/12"),
        ("ERC-721", "6", "6", "12/12"), ("DAO", "12", "12", "24/24"),
        ("Escrow", "6", "6", "11/12"), ("Vault", "6", "6", "12/12")]
tbl_shape = s.shapes.add_table(len(rows), 4, Inches(0.65), Inches(4.0), Inches(12.0), Inches(2.4))
table = tbl_shape.table
widths = [4.0, 2.4, 2.4, 3.2]
for i, wdt in enumerate(widths):
    table.columns[i].width = Inches(wdt)
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = table.cell(r, c)
        cell.text = val
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY if r == 0 else (LIGHT if r % 2 else WHITE)
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(13); p.font.name = FONT
            p.font.bold = (r == 0)
            p.font.color.rgb = WHITE if r == 0 else INK
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
footer(s, 6)
notes(s, "Almost every generated contract compiles: 71 of 72. The pro-tier escrow failure is a state-variable initialization error, so compilation is not the bottleneck. AI contracts are also much larger — median seven kilobytes of bytecode versus one kilobyte for the human baseline. All 112 audits returned schema-valid JSON, so the pipeline itself is stable.")

# ---------------------------------------------------------------- slide 7
s = prs.slides.add_slide(BLANK)
header(s, "RQ1 · Coverage", "Where each arm sees — and where it is blind")
picture(s, "coverage_heatmap.png", 0.65, 1.85, 4.5)
add_text(s, 5.5, 1.95, 7.2, 0.4, "READING THE MATRIX", size=11, color=BLUE, bold=True)
add_bullets(s, 5.5, 2.45, 7.2, 4.2, [
    ("Static is narrow but precise on EVM-level patterns. ", "It covers arithmetic and bad randomness, with partial unchecked-call coverage; it is near-zero on access control and DoS."),
    ("The LLM covers intent-level classes. ", "Access control, denial of service, arithmetic, front-running."),
    ("Hybrid is the union. ", f"F1 {fmt(CFG['hybrid']['f1'])} vs static {fmt(CFG['static']['f1'])} and LLM {fmt(CFG['llm']['f1'])}."),
    ("Category labels are noisy. ", f"Line-only matching raises LLM F1 to {fmt(S['line_only']['llm']['f1'])} and hybrid to {fmt(S['line_only']['hybrid']['f1'])}."),
    ("The classes are complementary, ", "not redundant: each arm covers what the other misses."),
], size=13.5, spacing=12)
footer(s, 7)
notes(s, "This is the core result. The heatmap shows coverage by class. Static analysis is strongest on arithmetic and bad randomness, with partial unchecked-call and reentrancy coverage; it is near-zero on access control and denial of service. The LLM auditor covers access control, DoS, arithmetic, and front running. The hybrid is the union, and its F1 is higher than either arm alone: 0.36 versus 0.23 and 0.33. Category labels are noisy: if we match on line overlap alone, the LLM rises to 0.49 and the hybrid to 0.50. The complementarity is the point.")

# ---------------------------------------------------------------- slide 8
s = prs.slides.add_slide(BLANK)
header(s, "RQ1 · Evidence", "Complementarity, not redundancy")
add_text(s, 0.65, 1.95, 5.9, 0.4, "BY CORPUS", size=11, color=BLUE, bold=True)
rows = [("Subset", "Static F1", "LLM F1", "Hybrid F1"),
        ("AI-generated (30)", fmt(BYC["generated"]["static"]["f1"]), fmt(BYC["generated"]["llm"]["f1"]), fmt(BYC["generated"]["hybrid"]["f1"])),
        ("Human (20)", fmt(BYC["human"]["static"]["f1"]), fmt(BYC["human"]["llm"]["f1"]), fmt(BYC["human"]["hybrid"]["f1"])),
        ("All (50)", fmt(CFG["static"]["f1"]), fmt(CFG["llm"]["f1"]), fmt(CFG["hybrid"]["f1"]))]
tbl = s.shapes.add_table(len(rows), 4, Inches(0.65), Inches(2.4), Inches(5.9), Inches(1.9)).table
for c, wdt in enumerate([2.2, 1.25, 1.2, 1.25]):
    tbl.columns[c].width = Inches(wdt)
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c); cell.text = val; cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY if r == 0 else (LIGHT if r % 2 else WHITE)
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(12); p.font.name = FONT; p.font.bold = (r == 0)
            p.font.color.rgb = WHITE if r == 0 else INK
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
add_text(s, 0.65, 4.65, 5.9, 1.6, "AI-generated contracts carry far more confirmed issues per contract (4.2 vs 2.25), so absolute F1 is lower there. The hybrid's gain over static is similar on both corpora.",
         size=12.5, color=INK2, line_spacing=1.15)
rect(s, 6.95, 1.95, 5.7, 4.35, LIGHT, radius=True)
add_text(s, 7.25, 2.18, 5.0, 0.4, "HUMAN BASELINE · CLASS RECALL", size=11, color=BLUE, bold=True)
add_text(s, 7.25, 2.65, 5.1, 1.0, f"{S['human_class_recall']['llm']['class_recall']*100:.0f}%", size=44, color=AQUA, bold=True)
add_text(s, 7.25, 3.65, 5.1, 0.4, "of known SmartBugs categories detected by the LLM arm", size=12.5, color=INK2)
add_text(s, 7.25, 4.25, 5.1, 0.4, f"Static: {S['human_class_recall']['static']['class_recall']*100:.0f}%  ·  Hybrid: {S['human_class_recall']['hybrid']['class_recall']*100:.0f}%", size=12.5, color=INK2)
add_text(s, 7.25, 4.85, 5.1, 1.0, "The LLM finds the known class in almost every human contract; precision, not just recall, is the remaining problem.",
         size=12.5, color=INK2, line_spacing=1.15)
footer(s, 8)
notes(s, "Splitting by corpus: the hybrid gain over static is almost identical on both corpora, about 0.13 F1 points. Absolute F1 is much lower on AI-generated contracts because they carry 4.2 confirmed issues per contract versus 2.25 for human code, and the Flash auditor misses more of them. On the human baseline, the LLM detects the known SmartBugs category in 97.5 percent of contracts versus 42.5 percent for static; precision, not class recall, is the remaining problem.")

# ---------------------------------------------------------------- slide 9
s = prs.slides.add_slide(BLANK)
header(s, "RQ2 · Cost", "What does the extra coverage cost?")
picture(s, "cost_frontier.png", 0.65, 1.9, 7.6)
rect(s, 8.55, 1.95, 4.1, 1.55, LIGHT, radius=True)
add_text(s, 8.8, 2.12, 3.6, 0.35, "USD PER 1,000 CONTRACTS", size=10.5, color=BLUE, bold=True)
add_text(s, 8.8, 2.5, 3.6, 0.55, f"${COST['hybrid']['mean_usd']*1000:.2f}", size=30, color=ORANGE, bold=True)
add_text(s, 8.8, 3.1, 3.6, 0.3, "Flash list price, off-peak", size=10.5, color=MUTED)
rect(s, 8.55, 3.7, 4.1, 1.55, LIGHT, radius=True)
add_text(s, 8.8, 3.87, 3.6, 0.35, "MARGINAL USD PER TRUE POSITIVE", size=10.5, color=BLUE, bold=True)
add_text(s, 8.8, 4.25, 3.6, 0.55, f"${COST['marginal_hybrid']['extra_usd_per_tp']*1000:.2f}", size=30, color=NAVY, bold=True)
add_text(s, 8.8, 4.85, 3.6, 0.3, f"per 1,000 contracts; +{COST['marginal_hybrid']['extra_true_positives']} true positives", size=10.5, color=MUTED)
add_text(s, 8.55, 5.5, 4.1, 1.0, "LLM-only and hybrid cost the same in LLM tokens; static analysis is effectively free at the margin. Hybrid is the better buy.",
         size=12.5, color=INK2, line_spacing=1.15)
footer(s, 9)
notes(s, "The cost frontier plots F1 against wall-clock time and dollars. Static analysis costs no API tokens and is fast. The LLM adds about eight-tenths of a cent per contract at Flash off-peak prices. Hybrid and LLM-only cost the same in tokens because Slither is local, but hybrid gets more true positives. The marginal cost per additional true positive is a fraction of a cent — easily justified against the cost of a missed exploit.")

# ---------------------------------------------------------------- slide 10
s = prs.slides.add_slide(BLANK)
header(s, "RQ3 · Exploitability", "Not every finding is a vulnerability")
picture(s, "exploitability.png", 0.65, 1.9, 7.7)
gen = S["exploitability"]["generated"]
rect(s, 8.6, 1.95, 4.0, 4.2, LIGHT, radius=True)
add_text(s, 8.85, 2.15, 3.5, 0.35, "EXPLOITABLE RATIO (E1+E2)", size=10.5, color=BLUE, bold=True)
add_text(s, 8.85, 2.55, 3.5, 0.65, f"{gen['all']['exploitable_ratio']*100:.0f}%", size=42, color=ORANGE, bold=True)
add_text(s, 8.85, 3.25, 3.5, 0.3, "of confirmed issues are exploitable or conditionally exploitable", size=10.5, color=INK2)
add_text(s, 8.85, 4.0, 3.5, 0.35, "SECURITY DEBT / CONTRACT", size=10.5, color=BLUE, bold=True)
debt = S["exploitability"].get("debt_by_model", {})
add_text(s, 8.85, 4.4, 3.5, 0.4, f"Flash {debt.get('flash', {}).get('mean_debt', 0):.1f}  ·  Pro {debt.get('pro', {}).get('mean_debt', 0):.1f}", size=22, color=NAVY, bold=True)
add_text(s, 8.85, 4.9, 3.5, 0.3, "severity-weighted, per labeled contract", size=10.5, color=MUTED)
add_text(s, 8.85, 5.35, 3.5, 0.7, "The E3 tail is large: raw counts overstate risk.", size=12.5, color=INK2)
footer(s, 10)
notes(s, "Not every finding is a vulnerability. Each confirmed issue gets an exploitability level: E1 exploitable under stated conditions, E2 conditionally exploitable, E3 not economically exploitable. About three-quarters fall in E1 or E2, and roughly a quarter are E3. That tail matters: a raw finding count overstates risk. Security debt is similar across tiers, with Pro slightly higher in this sample.")

# ---------------------------------------------------------------- slide 11
s = prs.slides.add_slide(BLANK)
header(s, "Sensitivity", "Prompt design vs model tier")
picture(s, "sensitivity.png", 0.65, 1.95, 4.9)
add_text(s, 5.9, 1.95, 6.7, 0.4, "DAO PROMPT-VARIATION STUDY", size=11, color=BLUE, bold=True)
add_bullets(s, 5.9, 2.45, 6.7, 3.8, [
    ("Security-aware prompt. ", "Adding checks-effects-interactions, explicit access control, and reentrancy guidance changes the finding mix."),
    ("Model tier. ", "The tiers differ, but the direction is not uniform across prompt variants."),
    ("Takeaway. ", "Prompt design is a cheap lever; model choice is not a substitute for review."),
], size=14, spacing=14)
add_text(s, 5.9, 5.9, 6.7, 0.5, "Descriptive only: three contracts per cell; no significance claim.", size=11, color=MUTED)
footer(s, 11)
notes(s, "The sensitivity study is deliberately small and descriptive. Adding a security-aware instruction to the DAO prompt changes the finding mix; Flash is flat and Pro moves toward more reported findings, which is a caution about reading direction from three contracts per cell. The practical reading is that prompt design is a cheap lever, but neither prompt nor model tier replaces review. With three contracts per cell, I do not claim statistical significance.")

# ---------------------------------------------------------------- slide 12
s = prs.slides.add_slide(BLANK)
header(s, "Recommendations", "What the results imply in practice")
cols = [
    ("AUDITORS", ["Run static analysis as the deterministic baseline.", "Spend LLM budget on access control, DoS, and intent-level logic.", "Budget by marginal cost per true positive, not token price."], BLUE),
    ("DEVELOPERS", ["Treat AI output as untrusted code.", "Compilation and ERC compliance are not security signals.", "Require a labeled audit record before deployment."], ORANGE),
    ("EDUCATORS", ["Teach the pipeline as a case study in complementarity.", "Use the corpus as a reproducible triage exercise.", "Show why exploitability, not counts, drives risk."], AQUA),
]
x = 0.65
for title, items, color in cols:
    rect(s, x, 1.95, 3.95, 4.35, LIGHT, radius=True)
    rect(s, x, 1.95, 3.95, 0.09, color)
    add_text(s, x + 0.28, 2.25, 3.4, 0.4, title, size=12, color=color, bold=True)
    add_bullets(s, x + 0.28, 2.8, 3.4, 3.3, items, size=13.5, spacing=12, bullet_color=color)
    x += 4.12
footer(s, 12)
notes(s, "Three practical recommendations. For auditors: use static analysis as the deterministic baseline and reserve the LLM for the classes where it adds coverage. For developers: treat AI-generated contracts as untrusted code, because compilation is not a security signal. For educators: use the corpus to teach complementarity and exploitability, not tool ranking.")

# ---------------------------------------------------------------- slide 13
s = prs.slides.add_slide(BLANK)
header(s, "Limitations", "What this study cannot claim")
add_bullets(s, 0.65, 1.95, 6.2, 4.5, [
    ("Scope. ", "Five task families and two model tiers; not a population estimate."),
    ("Labels. ", "AI-assisted, with adjudication; the LLM arm's coverage is therefore optimistic."),
    ("Exploitability. ", "A structured judgment, not an executed exploit; no mainnet deployment."),
    ("Drift. ", "Model versions and prices change; every run is dated."),
], size=14.5, spacing=14)
rect(s, 7.1, 1.95, 5.55, 4.4, LIGHT, radius=True)
add_text(s, 7.4, 2.2, 4.9, 0.4, "FUTURE WORK", size=11, color=BLUE, bold=True)
add_bullets(s, 7.4, 2.75, 4.9, 3.3, [
    "Dynamic confirmation: fuzzing and differential replay.",
    "DeFi protocol interactions and composability.",
    "Human double-labeling for a cleaner ground truth.",
    "Longitudinal re-runs as models and prices change.",
], size=13.5, spacing=12, bullet_color=ORANGE)
footer(s, 13)
notes(s, "The limitations are real. The corpus is five task families and two model tiers — a controlled comparison, not a population estimate. Labels are AI-assisted, so the LLM arm's coverage is optimistic. Exploitability is a judgment, not an executed exploit. And models drift, so every number is dated. The natural next step is dynamic confirmation and human double-labeling.")

# ---------------------------------------------------------------- slide 14
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, W, H, NAVY)
add_text(s, 0.85, 1.0, 11.5, 0.4, "CONCLUSION", size=14, color=RGBColor(0x9E, 0xC5, 0xF4), bold=True)
add_text(s, 0.85, 1.55, 11.5, 1.0, "Audit the writer, not just the code", size=40, color=WHITE, bold=True)
add_bullets(s, 0.85, 2.95, 11.2, 2.6, [
    ("Coverage is complementary. ", "Static owns low-level patterns; the LLM owns intent and access control; hybrid is the union."),
    ("Cost is small at the margin. ", "Less than a cent per contract buys more true positives than static alone."),
    ("Exploitability is the missing denominator. ", "Raw counts overstate risk; security debt separates detection from consequence."),
], size=17, spacing=16, color=WHITE, bullet_color=ORANGE)
add_text(s, 0.85, 6.0, 8.0, 0.4, "Thank you — questions welcome.", size=18, color=RGBColor(0xB7, 0xD3, 0xF6))
add_text(s, 10.6, 6.55, 2.0, 0.4, "14 / 15", size=12, color=RGBColor(0x89, 0x87, 0x81), align=PP_ALIGN.RIGHT)
notes(s, "To conclude: coverage is complementary, cost is small at the margin, and exploitability is the missing denominator. The contribution is a coverage–cost–exploitability framework and a reproducible pipeline, not a tool ranking. Thank you — I am happy to take questions.")

# ---------------------------------------------------------------- slide 15 (backup)
s = prs.slides.add_slide(BLANK)
header(s, "Declaration", "AI use and reproducibility")
add_bullets(s, 0.65, 1.95, 12.0, 4.3, [
    ("AI-generated content. ", "DeepSeek Flash and DeepSeek V4 Pro generated the contract corpus and performed the LLM audits as the object of study."),
    ("AI assistance. ", "Claude Code (DeepSeek V4 Flash backend) implemented the pipeline, ran the experiments, and drafted the report and slides."),
    ("Labels. ", "DeepSeek Pro primary, DeepSeek Flash second pass, LLM adjudication; author review before submission."),
    ("Reproducibility. ", "Prompts, model IDs, dates, temperatures, tool versions, manifest, findings, labels, and analysis scripts are included in the submission package."),
], size=14.5, spacing=14)
footer(s, 15)
notes(s, "This backup slide records the AI-use declaration required by the course. All model IDs, prompts, dates, and tool versions are in the appendix; the corpus, labels, findings, and scripts are in the submission package.")

path = OUT / "CSCI2730_Project_Slides.pptx"
prs.save(str(path))
print("saved", path, "slides:", len(prs.slides))
