"""Demo 6 data: the UCI PhiUSIIL Phishing URL dataset (CC BY 4.0, https://archive.ics.uci.edu/dataset/967), downloaded on
the VM into data/demo6/ (git-ignored). The URLs are data only: nothing is fetched or opened.

    python data/build_demo6.py
"""
import hashlib
import io
import zipfile
from pathlib import Path

import requests

URL = "https://archive.ics.uci.edu/static/public/967/phiusiil+phishing+url+dataset.zip"
OUT = Path(__file__).resolve().parent / "demo6"

OUT.mkdir(parents=True, exist_ok=True)
blob = requests.get(URL, timeout=300).content
print(f"downloaded {len(blob)} bytes, sha256 {hashlib.sha256(blob).hexdigest()}")
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    for name in z.namelist():
        if name.lower().endswith(".csv"):
            (OUT / Path(name).name).write_bytes(z.read(name))
            print(f"wrote data/demo6/{Path(name).name}")
