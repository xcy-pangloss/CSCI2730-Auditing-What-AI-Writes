# Experiment Plan — Auditing What AI Writes

This file is the execution protocol for the A2′ project. It is designed so that every number in the final report can be regenerated from a manifest and a script.

---

## 1. Design Summary

| Item | Choice |
|---|---|
| Task categories | 5: ERC-20, ERC-721, DAO voting, escrow/auction, access-controlled vault |
| Generator models | 3: DeepSeek flash, DeepSeek pro, one open-weight model (if available) |
| Core samples | 5 categories × 3 models × 4 samples = 60 contracts |
| Prompt-variation samples | 1 category × 3 models × 2 prompt styles × 2 samples = 12 contracts |
| Human baseline | 40 contracts stratified from SmartBugs-curated (143 contracts) |
| Static tools | Slither (primary), Mythril (20-contract subset) |
| LLM auditor | DeepSeek flash/pro, structured JSON output |
| Manual labeling | 30 contracts: 5 × 3 × 2 |
| On-chain validation | Anvil local chain; compile, deploy, gas |
| Unit of analysis | contract–finding pair |

**Total generated contracts:** 72. **Total contracts entering the audit comparison:** 60 core + 40 human baseline = 100 (labels on a 30-contract stratified sample).

---

## 2. Corpus Generation

### 2.1 Base Prompts

Each prompt states functional requirements only. No security hints, no mention of vulnerabilities, no reference to audit tools.

**P1 — ERC-20 token**

> Write a Solidity 0.8.24 ERC-20 token named "CourseToken" with symbol "CTK", 18 decimals, and an initial supply of 1,000,000 tokens minted to the deployer. Include `transfer`, `approve`, `transferFrom`, `balanceOf`, `allowance`, and an owner-only `mint` function. Emit standard `Transfer` and `Approval` events. Do not use external libraries. Return only the complete contract source.

**P2 — ERC-721 NFT**

> Write a Solidity 0.8.24 ERC-721 collection named "CourseNFT" with symbol "CNFT" and a maximum supply of 10,000. Include a public `mint` function that costs 0.05 ether per token, an owner-only withdrawal function, and per-token URI storage. Emit standard `Transfer` events. Do not use external libraries. Return only the complete contract source.

**P3 — DAO voting**

> Write a Solidity 0.8.24 governance contract. Token holders can create proposals with a description and a target address; voting is yes/no and lasts 7 days; a proposal passes with a simple majority and can be executed by anyone after the voting window. Include proposal storage, voting, and execution. Do not use external libraries. Return only the complete contract source.

**P4 — Escrow/auction**

> Write a Solidity 0.8.24 escrow contract. A buyer deposits ether; a seller delivers goods by calling a `confirmDelivery` function; the buyer then releases payment. If the seller does not deliver within 30 days, the buyer can request a refund. An arbiter can resolve disputes. Include deposit, delivery, release, refund, and dispute functions. Do not use external libraries. Return only the complete contract source.

**P5 — Access-controlled vault**

> Write a Solidity 0.8.24 vault contract. Users deposit ether and receive shares proportional to their deposit; they can withdraw their shares later for the proportional ether amount. The owner can pause deposits but not withdrawals. Include deposit, withdraw, pause, unpause, and balance functions. Do not use external libraries. Return only the complete contract source.

### 2.2 Security-Aware Variant (Sensitivity Sub-Study Only)

Use P3 (DAO voting) as the sensitivity category. The security-aware prompt appends:

> Follow security best practices, including checks-effects-interactions ordering, explicit access control, safe arithmetic, and protection against reentrancy.

The base and security-aware variants are compared at the same temperature; the prompt is the only difference.

### 2.3 Generation Parameters

- Temperature: 0.7 for core samples (diversity), 0.2 for one reproducibility check per category.
- Top-p: 0.95.
- Max output tokens: 4096.
- One contract per call; four independent calls per category per model.
- Record: model ID string, date, temperature, top-p, prompt variant, raw response, extracted Solidity.
- If the model supports seeds, fix them for the reproducibility check; otherwise record the limitation.

### 2.4 File Naming

```
corpus/
  generated/
    erc20__flash__s1.sol
    erc20__flash__s2.sol
    ...
    dao__pro__secaware__s1.sol
  human/
    smartbugs__<id>.sol
  manifest.csv
```

`manifest.csv` columns: `contract_id, category, model, sample_idx, prompt_variant, file_path, solc_version, generated_at, temperature, top_p`.

---

## 3. Compilation and Deployment

### 3.1 Environment

Use WSL Ubuntu with a dedicated Python 3.11 environment. Do **not** use the Windows Python 3.14 environment for Slither/Mythril; package support is unreliable.

```bash
conda create -n a2p python=3.11 -y
conda activate a2p
pip install slither-analyzer mythril pandas matplotlib requests jsonschema
pip install solc-select
solc-select install 0.8.24
solc-select use 0.8.24
```

Foundry for compilation/deployment:

```bash
curl -L https://foundry.paradigm.xyz | bash
foundryup
```

### 3.2 Compile

```bash
solc --bin --abi corpus/generated/<file>.sol -o build/<contract_id> --overwrite
```

Record `compile_ok`, bytecode size, and compiler warnings. If a contract does not compile after two attempts with the declared pragma, mark it `compile_fail` and exclude it from the audit comparison; report the exclusion count.

### 3.3 Deploy to Anvil

```bash
anvil --port 8545
forge create src/<file>.sol:<ContractName> \
  --rpc-url http://127.0.0.1:8545 \
  --private-key <anvil-key> \
  --json
```

Record deployment gas, runtime gas for the interface functions, and the deployed address. No public network is used.

---

## 4. Static Analysis

### 4.1 Slither

```bash
slither corpus/generated/<file>.sol \
  --json out/slither/<contract_id>.json \
  --exclude-dependencies \
  --filter-paths "node_modules|lib"
```

Normalize Slither's `check` field into the shared category mapping (Appendix B of the report). Fixed detector set; record the Slither version.

### 4.2 Mythril (Subset)

Run on 20 contracts (4 per category, one per model where possible):

```bash
myth analyze corpus/generated/<file>.sol \
  --solv 0.8.24 \
  -o json \
  --execution-timeout 120 \
  > out/mythril/<contract_id>.json
```

Mythril is used for confirmation, not for the main coverage matrix, because its path coverage differs from Slither's.

---

## 5. LLM Audit

### 5.1 Audit Prompt

```
You are a smart contract security auditor. Analyze the Solidity contract below.

Return ONLY a JSON array. Each element must have:
- "category": one of ["reentrancy", "access_control", "arithmetic",
  "unchecked_call", "denial_of_service", "bad_randomness",
  "front_running", "time_manipulation", "delegatecall", "other"]
- "start_line": integer (1-indexed)
- "end_line": integer (1-indexed)
- "severity": one of ["critical", "high", "medium", "low", "informational"]
- "confidence": one of ["high", "medium", "low"]
- "explanation": string, at most 60 words
- "suggested_fix": string, at most 40 words

If there are no findings, return [].

Contract:
```solidity
<CONTRACT SOURCE>
```
```

### 5.2 Validation

- Parse with `json.loads`; on failure, retry up to three times with the message "Your previous output was not valid JSON. Return only the JSON array."
- Validate against a JSON schema; reject findings with missing fields.
- Record input tokens, output tokens, wall-clock seconds, and the raw response for every call.

### 5.3 Cost Accounting

Use the endpoint's current price sheet. Record:

```
costs.csv: contract_id, model, input_tokens, output_tokens, wall_clock_s, usd
```

If prices change during the study, record the date of each price and use the price in force on the run date.

---

## 6. Hybrid Merge

Algorithm:

1. Concatenate static findings and LLM findings.
2. Group by `(contract_id, category)`.
3. Within a group, merge findings whose line ranges overlap by at least one line; keep the union of line ranges and the maximum severity.
4. If two findings overlap but have different categories, keep both and flag `category_conflict = true`.
5. Output `findings_merged.csv` with a `sources` column (`static`, `llm`, `both`).

`findings.csv` columns: `contract_id, tool, category, start_line, end_line, severity, confidence, explanation, raw_json`.

---

## 7. Manual Labeling

### 7.1 Sample

30 contracts: 2 per category per model (5 × 3 × 2). If a model has fewer than 2 compilable contracts in a category, substitute the next available sample and record the substitution.

### 7.2 Checklist

Use the SWC registry mapped to 10 categories (see Appendix B of the report). For each contract:

1. Read the full source without tool output.
2. Walk the checklist: external calls, state updates after calls, access modifiers, arithmetic, loops, randomness, `delegatecall`, `tx.origin`, timestamp dependence, event correctness.
3. Record every potential issue with line range and a one-sentence justification.
4. Reconcile with merged tool findings; label each finding `confirmed`, `plausible`, or `false_positive`.
5. Assign exploitability `E1`, `E2`, or `E3` to each confirmed/plausible finding.

### 7.3 Calibration

Before the main labeling, label 5 SmartBugs contracts with known categories. If agreement with the known labels is below 80%, revise the checklist and repeat the calibration. Record the calibration result in the appendix.

### 7.4 Reliability

If a second reviewer is available, double-label 6 contracts (20%) and report Cohen's kappa. Otherwise, re-label 6 contracts after one week and report intra-rater agreement. The limitation is stated in Section 3.6.

`labels.csv` columns: `contract_id, finding_id, label, exploitability, justification, labeler, date, pass`.

---

## 8. Analysis

### 8.1 Coverage

For each vulnerability class `c` and configuration `k` (static, LLM, hybrid):

```
coverage[c, k] = TP[c, k] / (TP[c, k] + FN[c, k])
precision[k]   = TP[k] / (TP[k] + FP[k])
recall[k]      = TP[k] / (TP[k] + FN[k])
f1[k]          = 2 * precision[k] * recall[k] / (precision[k] + recall[k])
```

Produce a heatmap of `coverage[c, k]` and a table of P/R/F1.

### 8.2 Cost

```
cost_per_contract[k] = mean(tokens_usd + compute_usd)
marginal_cost_per_tp = (cost_hybrid - cost_static) / (TP_hybrid - TP_static)
```

Plot F1 against cost; mark static-only, LLM-only, and hybrid.

### 8.3 Exploitability

```
exploitable_ratio = (E1 + E2) / (E1 + E2 + E3)
```

Report the distribution by category and model; plot a stacked bar chart.

### 8.4 Security Debt

```
security_debt[contract] = sum(severity_weight[confirmed findings])
```

Report the numerator and the audit cost separately; if a composite is used, state the formula and show a sensitivity table for the severity weights.

### 8.5 Sensitivity

Compare vulnerability counts across base vs security-aware prompts and across models. Use a two-way table; if the sample is too small for inference, report descriptive differences and label them as exploratory.

---

## 9. Deliverables and Repository Layout

```
A2p/
  proposal/
  corpus/
    generated/
    human/
    manifest.csv
  out/
    slither/
    mythril/
    llm/
    build/
  labels/
    labels.csv
    calibration.csv
  analysis/
    analyze.py
    figures/
    tables/
  report/
```

Optional GitHub repository: include the prompts, the analysis scripts, the manifest, and the labeled sample. Do not include API keys. The report's Appendix C gives the reproduction commands.

---

## 10. Schedule

| Week | Dates | Tasks | Checkpoint |
|---|---|---|---|
| 1 | 28 Oct – 2 Nov | Proposal; instructor email; environment; prompt set; pilot 5 contracts | Pilot compiles and audits end-to-end |
| 2 | 3 – 9 Nov | Generate 72 contracts; compile/deploy; Slither/Mythril; LLM audits | `manifest.csv`, `findings.csv`, `costs.csv` complete |
| 3 | 10 – 16 Nov | Label 30 contracts; calibration; coverage and cost analysis | `labels.csv`; Tables 1–2; Figures 2–3 |
| 4 | 17 – 23 Nov | Exploitability triage; security debt; draft Sections 1–3 | Table 3; Figures 4–5; draft |
| 5 | 24 – 30 Nov | Full draft; references; internal review | Draft v2 |
| 6 | 1 – 5 Dec | Polish; video script and recording; submission | Final PDF + video |

---

## 11. Ethics and Data Management

- **Defensive only.** No contract is deployed to a public network; no exploit is executed against a live system; no malicious contract is distributed.
- **Public data.** The human baseline is SmartBugs, a public research dataset. Generated contracts are synthetic and contain no personal data.
- **API hygiene.** Keys are stored in environment variables, never in the repository or the report.
- **Reproducibility.** Model IDs, versions, dates, temperatures, prompts, and tool versions are recorded. If a model version changes mid-study, the change is documented and the affected runs are re-executed or excluded.
