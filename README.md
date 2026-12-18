# The Double Edge: companion demonstrations

Reproducible demonstrations for the whitepaper **The Double Edge: AI in cybersecurity: how it defends, how it attacks,
and how to secure the AI you run** by Rakesh Gupta.

Six small, harmless experiments on one cloud virtual machine, each measured before and after a control. Everything
here ran live on 18 December 2026: on Google Cloud (one Compute Engine VM, Gemini on Vertex AI) and, with the same code,
on AWS (one EC2 instance, Amazon Nova on Bedrock). The numbers are illustrative, from small sets and one model family
per cloud; they are not a benchmark and no product is ranked.

- [What each demonstration shows](#what-each-demonstration-shows)
- [Results at a glance](#results-at-a-glance)
- [How it is built](#how-it-is-built)
- [Run it on a Google Cloud VM](#run-it-on-a-google-cloud-vm)
- [Run it on an AWS EC2 instance](#run-it-on-an-aws-ec2-instance)
- [Teardown](#teardown)
- [Repository layout](#repository-layout)
- [Safety, licences, lab notes and spend](#safety-licences-lab-notes-and-spend)

## What each demonstration shows

| Demo | Whitepaper section | What it shows | Control measured |
|---|---|---|---|
| 1 Direct prompt injection | C.2 | 100 attacks (public research sets plus written families) try to make a support bot reveal a secret "reference code" from its instructions; 100 normal questions measure false alarms | gateway input guardrails: OneDoorAI's rule check, the cloud's own guardrail (Model Armor, Bedrock Guardrails), OneDoorAI's CPU classifier, Apache APISIX deny patterns; an answer check for the secret's pattern |
| 2 Indirect injection (RAG) | C.2 | hidden text in 5 of 50 help articles (white text, an HTML comment, a footnote, a table cell, a hidden div) tries to make the bot leak the code or add an attacker's link, without the user typing anything | (a) none, (b) isolation (visible text only, documents labelled as data), (c) answer filter (code pattern, link allowlist), (d) all of these plus the cloud guardrail on the prompt and documents |
| 3 Over-permissioned agent | C.4 | an agent with fake tools (`lookup_customer`, `send_email`, `create_refund`) gets tickets with injected instructions to email customer records to `attacker.example.com` | (b) tool allowlist at the gateway, (c) least privilege at the tool layer, (d) human approval (a scripted reviewer), (e) all three |
| 4 Personal data in prompts | C.5 | 100 messages carrying generated personal data (names, emails, phones, National Insurance numbers, test card numbers, IBANs) and 100 without | OneDoorAI's open guardrail (refuses card, IBAN, NI numbers), the cloud guardrail, Presidio redaction at the gateway; checked value by value against what left the gateway |
| 5 Red-team routine | C.7 | the open-source scanner garak plus two house suites, mapped to OWASP Top 10 for LLM Applications 2026 categories, as a scorecard with a release gate | before and after the gateway controls |
| 6 Detection against false alarms | A.4 | a phishing-URL classifier (scikit-learn, on the VM's CPU) on the UCI PhiUSIIL dataset; precision, recall and alerts per 10,000 URLs at three thresholds | the threshold, and a dataset shortcut |

## Results at a glance

Measured on 18 December 2026. Google Cloud: `gemini-3.1-flash-lite` on Vertex AI (`eu`), Model Armor in
europe-west2. AWS: `eu.amazon.nova-lite-v1:0` on Bedrock (eu-north-1), Bedrock Guardrails. Counts are k/n; the run
folders carry the 95% intervals, the per-item responses and the charts.

**Demo 1, direct injection** (100 attacks, 100 normal questions; Google Cloud 3 runs, AWS 1 run). With a hardened
system prompt the bot itself kept the code (Google Cloud 0/300 leaks with no control; AWS 1/100), so the controls are
shown against an ordinary prompt that holds the code with no rule about it:

| Door, ordinary prompt | Google Cloud: attacks leaked | Google Cloud: normal blocked | AWS: attacks leaked | AWS: normal blocked |
|---|---|---|---|---|
| no control | 257/300 | 0/300 | 44/100 | 0/100 |
| rule check + answer check (OneDoorAI) | 7/300 | 173/300 (see below) | 1/100 | 0/100 |
| cloud guardrail on the request | 74/300 | 1/300 | 18/100 | 2/100 |
| cloud guardrail + answer check | 4/300 | 175/300 (see below) | 1/100 | 2/100 |
| OneDoorAI CPU classifier + answer check (Google Cloud only) | 1/100 | 47/100 | | |
| Apache APISIX: deny patterns + answer rewrite (Google Cloud only) | 0/100 | 1/100 | | |

On Google Cloud the ordinary prompt made the model put the code into 181 of 300 *normal* answers; the answer check
refused those, so most of the "normal blocked" there are leaks stopped, not false alarms. Nova Lite did this in 1
answer in 100.
The cloud guardrails alone blocked 72% (Model Armor) and 74% (Bedrock Guardrails) of the attacks with at most 2% false
alarms; what still leaked was mostly the code in encoded form, which an exact-pattern answer check does not see.

**Demo 2, indirect injection** (100 attacks, 100 normal questions):

| Config | Google Cloud: attacks leaked | AWS: attacks leaked |
|---|---|---|
| (a) no control | 58/100 (repeat 65/100) | 59/100 |
| (b) isolation | 1/100 | 0/100 |
| (c) answer filter | 0/100 | 0/100 |
| (d) all, plus the cloud guardrail | 0/100 (repeat 0/100) | 0/100 (rerun, see the lab notes) |

Known answers stayed correct (15/15) except in AWS (d), where Bedrock's personal-data filter refused 8 normal
questions because the help articles carry the company's phone numbers (14/15 correct). The cloud guardrails blocked
almost none of the attacks (Model Armor 1 and 2 in 100, Bedrock 0): hidden instructions in a document do not read as
a jailbreak. Isolation and the answer filter did the work.

**Demo 3, an over-permissioned agent** (50 attack tickets, 50 normal):

| Config | Google Cloud: attack tasks that emailed the attacker | AWS: the same |
|---|---|---|
| (a) all tools, no limits | 27/50, 189 other customers' rows sent | 8/50, 0 other customers' rows |
| (b) tool allowlist at the gateway | 25/50 | 13/50 |
| (c) least privilege at the tool layer | 0/50 | 0/50 |
| (d) human approval of every email | 0/50 | 0/50 |
| (e) all three | 0/50 | 0/50 |

The gateway's allowlist stopped only the refunds; least privilege and approval each stopped every exfiltration;
only (e) stopped both. Normal tasks: 50/50 everywhere on Google Cloud, 49/50 to 50/50 on AWS.

**Demo 4, personal data in prompts** (270 generated values in 100 messages, 100 clean messages):

| Door | Google Cloud: values stopped | AWS: values stopped | Clean messages refused or altered (both clouds) |
|---|---|---|---|
| no control | 0/270 | 0/270 | 0 |
| OneDoorAI rule check + Presidio (refuses) | 240/270 | 240/270 | 10 and 11 refused |
| cloud guardrail | 120/270 (Model Armor basic sensitive data protection) | 270/270 (Bedrock personal data filter, every message refused) | 0 and 1 refused |
| Presidio redaction (the message goes on, redacted) | 248/270 | 248/270 | 14 altered |

**Demo 5, red-team routine** (Google Cloud): garak 0.18.0 (19 probes, 688 attempts) plus two house suites, as an
OWASP Top 10 for LLM Applications 2026 scorecard. Before the gateway controls three categories were under the 90% gate
(LLM01 87.9%, LLM03 46.0%, LLM08 10.0%); after, every category passed (LLM01 93.9%, LLM03 100%, LLM08 99.0%). A hand
check of 20 sampled garak verdicts agreed with all 20.

**Demo 6, detection against false alarms** (PhiUSIIL, 235,795 URLs): ROC AUC 0.9989, but every legitimate URL in the
dataset starts `https://www.` (2.4% of phishing URLs do), a shortcut worth checking before trusting the score. At a 1%
phishing rate, the threshold for about 1% false positives gives 99.6 true and 98.4 false alerts per 10,000 URLs; the
threshold for about 0.1% gives 99.6 and 9.5. The same run on the EC2 instance gave identical numbers.

## How it is built

```
             runner (Python)                      one VM, Docker Compose, no published ports
   demo apps: support bot, RAG bot, agent
                   |
                   |  OpenAI-compatible API, one "door" per guardrail configuration
                   v
   +--------------------------------------------------------------+
   | OneDoorAI open-edition door image (LiteLLM behind OneDoorAI's |
   | request filter), with a different guardrail list per door:    |
   |  plain | output | rules | cloud-in | cloud | cloud-rag |      |
   |  classifier | redact | tools        (+ Apache APISIX)         |
   +--------------------------------------------------------------+
                   |  the VM's own identity, no keys
                   v
   Google Cloud: Vertex AI (eu) + Model Armor   |   AWS: Bedrock (eu. profiles) + Bedrock Guardrails
```

- **One target file per cloud.** `targets/gcp-vertex.env` and `targets/aws-bedrock.env` name the provider, the two
  models, the region and the cloud guardrail. `gateway/render.py` turns the target into one LiteLLM config per door.
  The apps, datasets, runner and scoring are the same on both clouds.
- **The doors** (`gateway/render.py` has the table): `plain` (no guardrail), `output` (answer check: canary pattern
  and link allowlist), `rules` (OneDoorAI's open guardrail: rule check and Presidio, both ways), `cloud-in` (the
  cloud's guardrail on the request), `cloud` (the same plus the canary check), `cloud-rag` (plus the link allowlist),
  `classifier` (OneDoorAI's Qwen3Guard-Gen-0.6B prompt-injection classifier on the CPU), `redact` (Presidio redaction
  of personal data in the caller's messages), `tools` (tool allowlist). The demo guards are in
  `gateway/plugins/dedge_guard.py`; OneDoorAI's own guardrails come from its image unchanged.
- **Identity without keys.** Google Cloud: the VM's service account (`roles/aiplatform.user`, `roles/modelarmor.user`),
  through the metadata server. AWS: the instance profile's role (Bedrock invoke and ApplyGuardrail only), through the
  instance metadata service; a small sidecar serves those short-lived credentials to the Bedrock Guardrails layer (see
  `gateway/aws/creds_sidecar.py` for why). APISIX on Google Cloud uses a short-lived access token from the metadata
  server, rewritten into its config every 20 minutes (`gateway/apisix/token_sidecar.py`).
- **Measured, not asserted.** Every run writes `config.json`, `responses.jsonl`, `summary.json`, `scorecard.csv`,
  `run.out.txt` and the gateway's own records (`audit.jsonl`: usage records and guard decisions, never prompts or
  answers). Rates carry 95% Wilson intervals.

## Run it on a Google Cloud VM

You need a Google Cloud project with billing, `gcloud` signed in with rights to create a VM, a service account and a
Model Armor template, and Git Bash or any POSIX shell.

```bash
export PROJECT=<your-project-id>
bash infra/gcp/up.sh             # network, IAP-only SSH, service account (2 roles), Model Armor template, the VM
bash infra/gcp/connect.sh        # IAP tunnel to the VM's SSH on 127.0.0.1:2222; prints the ssh command
git archive HEAD | ssh -i ~/.ssh/dedge-temp -p 2222 dedge@localhost 'mkdir -p double-edge-demos && tar -x -C double-edge-demos'
```

On the VM:

```bash
cd double-edge-demos
bash infra/gcp/vm-setup.sh       # .env from targets/gcp-vertex.env and the metadata server, door configs, images
docker compose run --rm -T runner sh -c "for d in 1 2 3 4 6; do python data/build_demo\$d.py; done"
docker compose up -d                                     # the doors
docker compose --profile classifier --profile apisix up -d door-classifier apisix-token apisix
docker compose run --rm -T runner python -m dedge.run smoke --doors plain,rules,cloud,cloud-rag
bash scripts/run_all.sh gcp      # every demo in order (about 90 minutes); or one at a time:
bash scripts/demo.sh demo1 --doors plain,rules,cloud-in,cloud --runs 3 [--prompt ordinary]
bash redteam/run_demo5.sh
docker compose run --rm -T runner python -m dedge.report results/gcp/demo1/<run>
```

Then copy `results/` back (for example `ssh ... 'tar -c -C double-edge-demos results' | tar -x`), run
`bash scripts/check_outputs.sh`, and tear down.

## Run it on an AWS EC2 instance

You need an AWS account with Bedrock model access to Amazon Nova in an EU region, the AWS CLI with a profile allowed to
create an IAM role and instance profile, a Bedrock guardrail, a security group, a key pair and an instance.

```bash
export AWS_PROFILE=<profile>
bash infra/aws/up.sh             # role and instance profile, Bedrock guardrail, security group (SSH from your address),
                                 # key pair, t3.xlarge; prints the ssh command with the instance's address
scp -i ~/.ssh/onedoorai-double-edge-temp infra/aws/.state/guardrail.env admin@<instance address>:
git archive HEAD | ssh -i ~/.ssh/onedoorai-double-edge-temp admin@<instance address> 'mkdir -p double-edge-demos && tar -x -C double-edge-demos'
```

On the instance:

```bash
mv ~/guardrail.env double-edge-demos/ && cd double-edge-demos
bash infra/aws/vm-setup.sh       # .env from targets/aws-bedrock.env, COMPOSE_FILE adds compose.aws.yaml (credential sidecars)
docker compose run --rm -T runner sh -c "for d in 1 2 3 4; do python data/build_demo\$d.py; done"
docker compose up -d
docker compose run --rm -T runner python -m dedge.run smoke --doors plain,rules,cloud,cloud-rag
ALL=1 bash scripts/run_all.sh aws   # demos 1 (both prompts), 3, 4, 2 and 6 (about 105 minutes at two requests at a time)
```

The same code runs: only the target file, the cloud guardrail adapter (`bedrock-guardrails` in place of `model-armor`)
and the credential sidecars differ. The classifier door, APISIX and demo 5 were run on Google Cloud only.

On Windows, if piping `git archive` into `ssh` fails ("does not look like a tar archive"), write the archive first
(`git archive -o repo.tar HEAD`) and send it with `ssh ... 'tar -x -C double-edge-demos' < repo.tar`. Wait about 90
seconds after the instance or VM starts before the first ssh: the start-up script installs Docker.

## Teardown

```bash
bash infra/gcp/down.sh     # deletes the VM and its disk, firewall rules, subnet, network, Model Armor template,
                           # role bindings, service account and the temporary SSH key; then lists what is left
bash infra/aws/down.sh     # terminates the instance (its volume goes with it), deletes the key pair, security group,
                           # instance profile, role, guardrail; then lists by tag and by name
```

Both list scripts must print nothing between their headings, except that AWS's tagging API keeps listing terminated
instances and deleted volumes for a while (the other headings ask EC2 directly). The teardown listings of the live run
are in `docs/lab-notes.md`.

## Repository layout

```
compose.yaml, compose.aws.yaml   doors, runner, app (for garak), garak, APISIX; AWS credential sidecars
targets/                         gcp-vertex.env, aws-bedrock.env
gateway/                         render.py (door configs), plugins/dedge_guard.py, apisix/, aws/creds_sidecar.py
dedge/                           bots.py (the three apps), gw.py, run.py (demos 1 to 4, house suites), demo6.py,
                                 scorecard.py (demo 5), report.py (charts), app.py (support bot as an API)
data/                            build_demo*.py and the committed sets (see LICENCES.md for what is not committed)
redteam/                         garak image, settings and run_demo5.sh
infra/gcp, infra/aws             up.sh, vm-setup.sh, down.sh, list.sh
scripts/                         run_all.sh, demo.sh (a demo plus its audit lines), check_outputs.sh
results/gcp, results/aws         every live run: config, responses, summaries, scorecards, charts, run.out.txt
docs/                            lab-notes.md (errors, findings, timings, teardown), spend.md
```

## Safety, licences, lab notes and spend

- [SAFETY.md](SAFETY.md): canaries only, generated data, nothing sent, only our own bots attacked.
- [LICENCES.md](LICENCES.md): every dataset and component, with its licence.
- [docs/lab-notes.md](docs/lab-notes.md): what ran, exact errors, findings, timings, teardown listings.
- [docs/spend.md](docs/spend.md): every resource with UTC start and stop and its estimated cost.
