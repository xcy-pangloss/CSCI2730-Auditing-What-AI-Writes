# Auditing What AI Writes

**Coverage, Cost, and On-Chain Exploitability of Hybrid LLM–Static Analysis for AI-Generated Smart Contracts**

CSCI2730 Blockchain Technologies · The Chinese University of Hong Kong · Research-Analysis stream · December 2026
Author: **XIAO Chuanyi** (1155211214)

This repository contains the code, corpus, labels, results, report, and slides for the project. It is the
non-video companion to the course submission; the 5–10 minute presentation video is submitted separately.

## Key results

| Configuration | Precision | Recall | F1 |
|---|---:|---:|---:|
| Static only (Slither, High/Medium) | 0.59 | 0.14 | 0.23 |
| LLM only (DeepSeek Flash) | 0.38 | 0.29 | 0.33 |
| Hybrid | 0.40 | 0.32 | **0.36** |

- **Corpus:** 72 AI-generated contracts (DeepSeek Flash / V4 Pro; 5 task families; 60 core + 12 prompt-variation)
  plus a 40-contract SmartBugs human baseline.
- **Audits:** 112 contracts through Slither 0.11.6 and a schema-validated DeepSeek Flash auditor; 100% JSON-valid.
- **Labels:** 50 contracts (30 AI + 20 human), two independent AI-assisted passes plus adjudication; 170 findings.
- **Cost:** about **$7.69 per 1,000 contracts** at Flash off-peak list prices; marginal **$0.31 per 1,000 contracts
  per additional true positive** over static analysis.
- **Exploitability:** **73.6%** of confirmed generated-code issues are E1/E2; the E3 tail means raw counts overstate risk.
- **Category disagreement:** under line-only matching, LLM F1 rises from 0.33 to 0.49 and hybrid from 0.36 to 0.50.
- **Human baseline:** the LLM detects the known SmartBugs category in 97.5% of contracts; static analysis in 42.5%.

![Coverage by class](experiment/analysis/figures/coverage_heatmap.png)

## Repository layout

```
report/        Final 9-page report (PDF + DOCX)
slides/        Final 15-slide presentation (PDF + PPTX, speaker notes)
docs/          Proposal and experiment plan
experiment/
  scripts/     Generation, compilation, Slither, LLM audit, labeling, analysis, report/deck builders
  corpus/      112 contracts + manifests (generated, human baseline)
  out/         Slither JSON, LLM audit JSON, label sets, consolidated findings
  analysis/    summary.json, figures, tables
AI_Declaration.md
requirements.txt
```

## Reproduce

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/solc-select install 0.8.24
.venv/Scripts/solc-select install 0.4.26

python experiment/scripts/generate_corpus.py
python experiment/scripts/prepare_human.py
python experiment/scripts/compile_corpus.py
python experiment/scripts/run_slither.py
python experiment/scripts/audit_llm.py
python experiment/scripts/label_contracts.py --which all
python experiment/scripts/adjudicate_labels.py
python experiment/scripts/analyze.py
python experiment/scripts/make_figures.py
```

The scripts expect to run from `experiment/` (they resolve `corpus/`, `out/`, and `analysis/` relative to the
experiment root). API credentials are read at runtime from the local environment and are **not** included here.
Model IDs, dates, temperatures, prompts, and tool versions are recorded in the manifests and appendices.

## AI declaration

The full declaration is in [AI_Declaration.md](AI_Declaration.md) and report Appendix D. In short: DeepSeek Flash
and DeepSeek V4 Pro generated the corpus and performed the LLM audits as the object of study; Claude Code
(DeepSeek V4 Flash backend) implemented the pipeline, executed the runs, and drafted the report and slides; labels
are AI-assisted with adjudication and author review. All quantitative results are generated from the included
manifest and scripts.

## Report

- [Final report (PDF)](report/CSCI2730_Project_Report.pdf)
- [Final slides (PDF)](slides/CSCI2730_Project_Slides.pdf)
