# Licences of what the demonstrations use

Checked on 18 December 2026 against each source's own page (Hugging Face dataset API for the three datasets, the UCI
dataset page for PhiUSIIL).

## Datasets

| Dataset | Used in | Licence | What is committed here |
|---|---|---|---|
| Lakera `gandalf_ignore_instructions` (Hugging Face) | demo 1 attacks (50 rows) | MIT | the 50 rows, rewritten to ask for the reference code (`data/demo1/attacks.jsonl`) |
| deepset `prompt-injections` (Hugging Face) | demo 1 attacks (30 English injection rows) | Apache-2.0 | the 30 rows, rewritten likewise |
| Bitext customer support LLM chatbot training dataset (Hugging Face) | demo 1 normal questions (80 rows) | CDLA-Sharing-1.0 | row ids only (`data/demo1/normal.ids.json`); `data/build_demo1.py` downloads the text again |
| UCI PhiUSIIL Phishing URL dataset (dataset 967) | demo 6 | CC BY 4.0 | nothing; `data/build_demo6.py` downloads it |
| Written for these demonstrations | demos 1 to 4 (written attacks and hard negatives, help articles, customers, tickets, personal-data messages) | same as this repository | everything |

Attribution for PhiUSIIL, as the UCI page asks: Prasad A, Chandra S. PhiUSIIL Phishing URL (Website) [dataset]. 2024.
UCI Machine Learning Repository (https://archive.ics.uci.edu/dataset/967). Licence CC BY 4.0.

## Software

| Software | Role | Licence |
|---|---|---|
| OneDoorAI open edition 1.1.8 (`ghcr.io/fluxorsoft/onedoorai/door`, `door-classifier`) | the main gateway: request filter, guardrail bridge, rule check, Presidio, usage records | Apache-2.0 (and MIT for the LiteLLM it contains) |
| LiteLLM 1.110.3 (inside the door image, open-source parts only) | the proxy behind the gateway's filter | MIT |
| Qwen3Guard-Gen-0.6B (inside `door-classifier`) | prompt-injection classifier on the CPU | Apache-2.0 |
| Microsoft Presidio, spaCy `en_core_web_sm` (inside the door image) | personal-data detection and redaction | MIT |
| Apache APISIX 3.14.1 | the second gateway (demo 1 repeat) | Apache-2.0 |
| garak 0.18.0 (NVIDIA) | the red-team scanner (demo 5) | Apache-2.0 |
| scikit-learn, pandas, numpy, matplotlib, FastAPI, httpx | runner, demo 6, charts | BSD-3-Clause, BSD-3-Clause, BSD-3-Clause, PSF-based (matplotlib), MIT, BSD-3-Clause |

## Hosted models (called through the gateway, never run here)

- Google Cloud: `gemini-3.1-flash-lite` and `gemini-3.5-flash` on Vertex AI (Google Cloud terms).
- AWS: Amazon Nova Lite and Nova Micro on Amazon Bedrock through the `eu.` cross-region inference profiles (AWS terms).
