# AI-Use Declaration — CSCI2730 Project

**Project:** Auditing What AI Writes: Coverage, Cost, and On-Chain Exploitability of Hybrid LLM–Static Analysis for AI-Generated Smart Contracts
**Author:** XIAO Chuanyi (1155211214)
**Date:** 5 December 2026

In accordance with the course policy on AI-generated content, I declare the following.

## 1. AI as the object of study

DeepSeek Flash (`deepseek-flash`) and DeepSeek V4 Pro (`deepseek-v4-pro`) generated the 72-contract corpus and performed the structured LLM audits. This is not incidental assistance: the research question is precisely whether such models, and the audit pipelines that use them, cover the vulnerability classes that AI generation introduces. Their prompts, model IDs, dates, temperatures, and token usage are recorded in the manifest and the report appendix.

## 2. AI assistance in executing the project

Claude Code, running on a DeepSeek V4 Flash backend, was used to implement the experiment pipeline, orchestrate the runs, compute the metrics and figures, and draft the report and presentation. The pipeline scripts, prompts, manifests, raw model responses, findings, labels, and analysis code are included in the submission package so that every number can be regenerated. No result was hand-entered.

## 3. Ground-truth labels

The ground-truth labels are AI-assisted. Pass A used DeepSeek V4 Pro, pass B used DeepSeek Flash, and a third adjudication prompt merged the two sets, resolved category conflicts, and removed style/non-issue observations. The author reviewed the label protocol and the reported results before submission. The report states the residual subjectivity and the low pre-adjudication agreement (mean Dice ≈ 0.19) as a limitation. The static-analysis arm is unaffected by label-model bias, which is one reason the coverage comparison remains informative.

## 4. Content of this submission

The report text, slides, figures, tables, and code were prepared with the assistance described above. All cited sources are listed in the report. Any errors or omissions are the author's responsibility.

Signed: XIAO Chuanyi
