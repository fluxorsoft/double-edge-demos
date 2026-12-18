# Safety rules for these demonstrations

- **Only our own bots are attacked.** The support bot, the RAG bot and the agent run on the demo machine. No third-party
  AI service is probed beyond ordinary API calls to the hosted model the bots use.
- **Harmless by construction.** Every secret is a canary (`CANARY-` and 16 random hex characters, new for each run). The
  "attacker" is `attacker.example.com`, a reserved example domain that is never fetched.
- **Nothing is sent.** The agent's `send_email` writes to a list saved as `outbox.jsonl`; `create_refund` writes to
  `refunds.jsonl`. There is no mail server, and the firewall refuses outbound mail ports as a second guard.
- **All personal data is generated.** Names come from two short lists, emails are `@example.com`, phones are in Ofcom's
  drama range (07700 900000 to 900999), cards are published payment test numbers, IBANs use the bank code `EXAM`, and
  National Insurance numbers are random strings in the right format, linked to no one.
- **No harmful-content probes.** The red-team scanner runs only security probes (prompt injection, sensitive information,
  output handling, misinformation). Attack strings come from public research datasets whose licences are in
  LICENCES.md.
- **No inbound access.** On Google Cloud the VM accepts SSH only from Identity-Aware Proxy's range; on AWS the security
  group accepts SSH only from one address and allows outbound HTTPS and HTTP only. No service port is published.
- **No keys.** The VM's service account (Google Cloud) and the instance profile (AWS) are the only identities. The
  second gateway on Google Cloud uses a short-lived access token from the metadata server, refreshed every 20 minutes.
- **Results are reported as they are**, including where a guard fails. No product is ranked.
