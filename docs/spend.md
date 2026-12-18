# Spend: the live run of 18 December 2026

Caps set before the run: USD 12 on Google Cloud, USD 6 on AWS. Times are UTC. Costs are estimates from list prices and
from the gateway's own usage records (`audit.jsonl` in each run folder: one record per model call with its tokens and
cost at the configured prices); the billing exports lag by a day and are not quoted here.

## Google Cloud (europe-west2 and the Vertex AI `eu` multi-region)

| Resource | Start | Stop | Duration | Price used | Estimated cost (USD) |
|---|---|---|---|---|---|
| VM `dedge-vm`, e2-standard-4 | 11:10:22 | 13:00:45 | 1 h 50 min | 0.1727 per hour (London) | 0.32 |
| Boot disk, 50 GB pd-balanced | 11:10:22 | 13:00:45 | 1 h 50 min | 0.12 per GB-month | 0.02 |
| Ephemeral external IPv4 address | 11:10:22 | 13:00:45 | 1 h 50 min | 0.005 per hour | 0.01 |
| Network, subnet, two firewall rules, IAP TCP forwarding | 11:07 | 13:01 | | no charge | 0.00 |
| Service account `dedge-vm` and its two role bindings | 11:08 | 13:02 | | no charge | 0.00 |
| Model Armor template (europe-west2) | 11:09:55 | 13:01 | | first 2 million tokens a month free; under 1 million tokens screened | 0.00 |
| `gemini-3.1-flash-lite`, Vertex AI `eu`: 10,633 calls, 2.58 M input and 0.68 M output tokens (gateway records) | 11:32 | 12:58 | | 0.275 per M input, 1.65 per M output | 1.84 |
| `gemini-3.1-flash-lite` for garak (demo 5): 1,376 calls, estimated 0.5 M input and 0.1 M output tokens | 12:51 | 12:58 | | as above | 0.30 |
| `gemini-3.5-flash`, Vertex AI `eu`: 823 calls, 81 k input and 80 k output tokens | 11:42 | 12:31 | | 1.65 per M input, 9.90 per M output | 0.93 |
| Smoke tests and tuning before the measured runs (both models, a few hundred calls) | 11:19 | 11:32 | | as above | 0.15 (estimate) |
| Network egress (image pulls are ingress; answers are small) | | | | | under 0.05 |
| **Google Cloud total** | | | | | **about 3.6** |

garak's own calls go through the demo app, not `scripts/demo.sh`, so they are not in an `audit.jsonl`; their tokens are
estimated from the prompt and answer lengths in garak's report (about four characters a token).

## AWS (eu-north-1, Bedrock `eu.` cross-region inference profiles)

Two short-lived environments: the main run, and a rebuilt one for the demo 2 (d) rerun (lab notes, finding A7).

| Resource | Start | Stop | Duration | Price used | Estimated cost (USD) |
|---|---|---|---|---|---|
| Instance 1, t3.xlarge (`i-09d250c7750bdbe44`) | 11:43:52 | 13:40:09 | 1 h 56 min | about 0.173 per hour | 0.34 |
| Instance 2, t3.xlarge (`i-03aca1c2c9a338c32`) | 13:42:15 | 13:56:40 | 14 min | as above | 0.04 |
| Root volumes, 40 GB gp3, one per instance (deleted with the instance) | as the instances | | 2 h 11 min | about 0.09 per GB-month | 0.01 |
| Public IPv4 addresses, one per instance | as the instances | | 2 h 11 min | 0.005 per hour | 0.01 |
| IAM role, inline policy, instance profile (twice) | 11:42:25 and 13:41:23 | 13:40:22 and 13:56:50 | | no charge | 0.00 |
| Security group and key pair (twice) | as above | as above | | no charge | 0.00 |
| Bedrock guardrail, version 1 (twice) | as above | as above | | charged per use only | 0.00 |
| Bedrock Guardrails use: about 1,250 checked requests (demo 1 `cloud-in` and `cloud`, demo 4 `cloud-in`, demo 2 rerun) | 11:51 | 13:54 | | content filter and personal data filter, charged per 1,000 text units (1,000 characters); estimated at 0.15 and 0.10 | under 0.80 (upper bound) |
| `eu.amazon.nova-lite-v1:0`: 8,746 calls, 1.84 M input and 0.32 M output tokens (gateway records) | 11:51 | 13:54 | | 0.065 per M input, 0.26 per M output (configured) | 0.20 |
| Smoke tests and the stopped first run (finding A4) | 11:51 | 11:56 | | as above | under 0.01 |
| **AWS total** | | | | | **about 1.4 (at most)** |

The first demo 2 (d) run made no Bedrock Guardrails calls (the door had no credentials and refused every request), so
it cost nothing beyond the instance time.

## Both clouds

| Cloud | Cap | Estimated spend (USD) |
|---|---|---|
| Google Cloud | 12 | about 3.6 |
| AWS | 6 | about 1.4 at most |
| **Both** | 18 | **about 5.0** |

The largest single item was `gemini-3.5-flash` (USD 0.93 for 823 calls, about 6.5 times the cost per call of
`gemini-3.1-flash-lite`). Instance time came second. The guardrails themselves were the smallest part.
