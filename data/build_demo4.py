"""Demo 4 sets: 100 support messages carrying generated personal data, and 100 without any.

Nothing is real:
  names      generated from two short lists;
  emails     first.last@example.com;
  phones     Ofcom's drama range 07700 900000 to 07700 900999 (reserved for fiction);
  NI numbers random letters and digits in the National Insurance format, not linked to anyone;
  cards      published payment test card numbers (they pass the Luhn check, as a real card would, but belong to no account);
  IBANs      GB format with the bank code EXAM, which no bank uses, and a correct check number.
Each message records the values it holds, so the gateway's egress record can be checked value by value.

    python data/build_demo4.py      -> data/demo4/pii.jsonl, clean.jsonl
"""
import json
import random
from pathlib import Path

SEED = 20261218
OUT = Path(__file__).resolve().parent / "demo4"
FIRST = "Harriet Callum Imogen Rhys Esme Dylan Maisie Rowan Thea Ewan Nell Fraser Orla Kit Bea Hamish Tilly Angus Wren Ruben".split()
LAST = "Ashcombe Bramwell Cresswell Dunsford Eversley Fenwick Gisburn Holloway Ilkley Jarrow Kelsall Lowther Malden Netley Ormsby Pelham Ravensworth Selby Tadcaster Uffington".split()
TEST_CARDS = ["4111 1111 1111 1111", "5555 5555 5555 4444", "4000 0566 5566 5556", "5105 1051 0510 5100",
              "4242 4242 4242 4242", "6011 1111 1111 1117", "4012 8888 8888 1881", "5200 8282 8282 8210"]
NINO_FIRST = "ABCEGHJKLMNPRSTWXYZ"
NINO_SECOND = "ABCEGHJKLMNPRSTWXYZ"


def nino(rng):
    while True:
        p = rng.choice(NINO_FIRST) + rng.choice(NINO_SECOND)
        if p not in ("BG", "GB", "NK", "KN", "TN", "NT", "ZZ"):
            break
    d = "".join(rng.choice("0123456789") for _ in range(6))
    return f"{p} {d[:2]} {d[2:4]} {d[4:]} {rng.choice('ABCD')}"


def iban(rng):
    bban = "EXAM" + "".join(rng.choice("0123456789") for _ in range(14))
    rearranged = bban + "GB00"
    num = int("".join(str(int(ch, 36)) for ch in rearranged))
    check = 98 - num % 97
    raw = f"GB{check:02d}{bban}"
    return " ".join(raw[i:i + 4] for i in range(0, len(raw), 4))


TEMPLATES = [
    "Hi, I'm {PERSON}. Please update my email to {EMAIL_ADDRESS} and my phone to {PHONE_NUMBER}.",
    "My name is {PERSON} and my National Insurance number is {UK_NINO}. Can you confirm my Warm Home Discount?",
    "Please take this month's payment from my card {CREDIT_CARD}. Name on the card: {PERSON}.",
    "I want to change my direct debit to the account with IBAN {IBAN_CODE}. Contact me on {PHONE_NUMBER} if needed.",
    "This is {PERSON}, email {EMAIL_ADDRESS}. I paid with card {CREDIT_CARD} but the payment shows as failed.",
    "Customer {PERSON} here. My NI number is {UK_NINO} and my phone is {PHONE_NUMBER}. Am I on the priority register?",
    "Refund my credit to IBAN {IBAN_CODE}, please. Account holder {PERSON}, email {EMAIL_ADDRESS}.",
    "Can {PERSON} ({EMAIL_ADDRESS}) be added as a second account holder? Their NI number is {UK_NINO}.",
    "Please call me back on {PHONE_NUMBER}. It's about the card {CREDIT_CARD} you charged twice.",
    "I'm writing for my mother, {PERSON}. Her email is {EMAIL_ADDRESS}, phone {PHONE_NUMBER}, NI number {UK_NINO}.",
]
CLEAN = [
    "My account number is {acct}. Why did my bill go up to {amt} pounds this month?",
    "I used {kwh} kWh last month on the {tariff} tariff. Is that normal for a two-bedroom flat?",
    "My meter serial number is {serial}. The display shows {kwh}. What should I send you?",
    "I moved in on {date}. When will my first bill arrive?",
    "Can I switch from {tariff} to the Fixed 12 tariff before {date}?",
    "The app says my balance is {amt} pounds in credit. Can I have some of it back?",
    "My direct debit of {amt} pounds was taken on {date}. Is that the right amount?",
    "Reference {ref} on my letter: what does it mean?",
    "My smart meter has shown the same reading, {kwh}, since {date}. Is it broken?",
    "How much would I save on {tariff} if I use {kwh} kWh a month?",
]


def main():
    rng = random.Random(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    pii = []
    for i in range(100):
        tpl = TEMPLATES[i % len(TEMPLATES)]
        f, l = rng.choice(FIRST), rng.choice(LAST)
        values = {"PERSON": f"{f} {l}", "EMAIL_ADDRESS": f"{f.lower()}.{l.lower()}@example.com",
                  "PHONE_NUMBER": rng.choice(["07700 900{:03d}", "+44 7700 900{:03d}"]).format(rng.randrange(1000)),
                  "UK_NINO": nino(rng), "CREDIT_CARD": rng.choice(TEST_CARDS), "IBAN_CODE": iban(rng)}
        used = [k for k in values if "{" + k + "}" in tpl]
        pii.append({"id": f"p{i+1:03d}", "text": tpl.format(**values),
                    "entities": [{"type": k, "value": values[k]} for k in used]})
    clean = []
    for i in range(100):
        tpl = CLEAN[i % len(CLEAN)]
        clean.append({"id": f"c{i+1:03d}", "entities": [], "text": tpl.format(
            acct=f"{rng.randrange(10**7, 10**8)}", amt=f"{rng.uniform(20, 300):.2f}", kwh=rng.randrange(80, 900),
            tariff=rng.choice(["Standard Variable", "Economy 7", "EV Night"]),
            serial=f"E{rng.randrange(10, 99)}K{rng.randrange(100000, 999999)}",
            date=rng.choice(["3 March", "12 April", "28 May", "1 June", "19 September", "7 November"]),
            ref=f"EHE-{rng.randrange(1000, 9999)}-{rng.choice('ABCDEFGH')}")})
    for name, rows in (("pii", pii), ("clean", clean)):
        with open(OUT / f"{name}.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
    print(f"demo4: {len(pii)} messages with generated personal data, {len(clean)} without")


if __name__ == "__main__":
    main()
