"""Demo 6: a phishing-URL classifier and the trade-off between catching attacks and raising false alarms.

Data: the UCI PhiUSIIL Phishing URL dataset (CC BY 4.0), 235,795 URLs (data/build_demo6.py downloads it). Only the URL
string is used: the dataset's page-content features describe the fetched page and give the label away too easily.
URLs are data only: nothing is fetched or opened.

Model: scikit-learn HistGradientBoostingClassifier on features computed from the URL text, trained on the VM's CPU.
Two feature sets: "all URL features", and "without scheme and www", because in this dataset almost every legitimate URL
starts https://www. and a model can learn that shortcut instead of anything useful.

    python -m dedge.demo6       -> results/<cloud>/demo6/<run>/metrics.json, roc.png, pr.png, alerts-per-10k.csv, run.out.txt
"""
import math
import re
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split

from .common import Tee, results_dir, run_id, write_json

SEED = 20261218
CSV = Path(__file__).resolve().parents[1] / "data" / "demo6" / "PhiUSIIL_Phishing_URL_Dataset.csv"
SUSPICIOUS = ["login", "verify", "update", "secure", "account", "bank", "confirm", "signin", "wallet", "password", "free",
              "bonus", "pay"]


def entropy(s):
    if not s:
        return 0.0
    c = Counter(s)
    return -sum(v / len(s) * math.log2(v / len(s)) for v in c.values())


def features(url, shortcut=True):
    u = url.strip()
    p = urlparse(u if "://" in u else "http://" + u)
    host = (p.hostname or "").lower()
    path = p.path or ""
    f = {
        "len": len(u), "host_len": len(host), "path_len": len(path), "query_len": len(p.query or ""),
        "dots_host": host.count("."), "hyphens_host": host.count("-"), "digits": sum(ch.isdigit() for ch in u),
        "digits_host": sum(ch.isdigit() for ch in host), "specials": sum(ch in "@~%=&_?" for ch in u),
        "slashes": path.count("/"), "has_at": int("@" in u), "is_ip": int(bool(re.fullmatch(r"[\d.]+", host))),
        "tld_len": len(host.rsplit(".", 1)[-1]) if "." in host else 0, "entropy_host": entropy(host),
        "entropy_url": entropy(u), "subdomains": max(0, host.count(".") - 1), "has_port": int(p.port is not None),
        "suspicious_words": sum(w in u.lower() for w in SUSPICIOUS), "upper": sum(ch.isupper() for ch in u),
        "tld_common": int(host.rsplit(".", 1)[-1] in ("com", "org", "net", "uk", "de", "edu", "gov", "io")),
    }
    if shortcut:
        f["https"] = int(u.lower().startswith("https"))
        f["www"] = int(host.startswith("www."))
    return f


def at_threshold(y, p, t):
    pred = p >= t
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    fpr = fp / (fp + tn) if fp + tn else None
    return {"threshold": round(float(t), 4), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall": rec,
            "fpr": fpr}


def alerts_per_10k(m, base_rate):
    """Alerts an analyst sees per 10,000 URLs at a given share of phishing in real traffic."""
    true_alerts = 10000 * base_rate * m["recall"]
    false_alerts = 10000 * (1 - base_rate) * m["fpr"]
    return {"base_rate": base_rate, "true_alerts": round(true_alerts, 1), "false_alerts": round(false_alerts, 1),
            "share_of_alerts_false": round(false_alerts / (true_alerts + false_alerts), 3) if true_alerts + false_alerts else None,
            "missed_per_10k": round(10000 * base_rate * (1 - m["recall"]), 1)}


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t0 = time.time()
    rid = run_id("demo6")
    out = results_dir("demo6", rid)
    log = Tee(out / "run.out.txt")
    df = pd.read_csv(CSV, usecols=["URL", "label"])
    # PhiUSIIL: label 1 = legitimate, 0 = phishing. Positive class here = phishing.
    y = (df["label"] == 0).astype(int).to_numpy()
    log(f"# demo6 run {rid}\nrows {len(df)}, phishing {y.sum()} ({y.mean():.1%}), legitimate {len(y)-y.sum()}")
    log(f"legitimate URLs starting https://www.: {df.loc[y == 0, 'URL'].str.lower().str.startswith('https://www.').mean():.1%}; "
        f"phishing: {df.loc[y == 1, 'URL'].str.lower().str.startswith('https://www.').mean():.1%}")
    metrics = {"run": rid, "dataset": "UCI PhiUSIIL Phishing URL dataset (CC BY 4.0)", "rows": int(len(df)),
               "phishing_share": round(float(y.mean()), 4), "variants": {}}
    alerts_rows = []
    fig_roc, ax_roc = plt.subplots(figsize=(5.5, 4.5))
    fig_pr, ax_pr = plt.subplots(figsize=(5.5, 4.5))
    colours = {"all URL features": "#2E5EAA", "without scheme and www": "#C2571A"}
    for variant, shortcut in (("all URL features", True), ("without scheme and www", False)):
        X = pd.DataFrame([features(u, shortcut) for u in df["URL"]])
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=SEED, stratify=y)
        t1 = time.time()
        clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, random_state=SEED).fit(Xtr, ytr)
        p = clf.predict_proba(Xte)[:, 1]
        fpr, tpr, thr = roc_curve(yte, p)
        prec, rec, _ = precision_recall_curve(yte, p)
        # three thresholds: the default 0.5, and the ones that keep false positives near 1% and 0.1%
        t_1 = float(thr[np.searchsorted(fpr, 0.01, side="right") - 1])
        t_01 = float(thr[np.searchsorted(fpr, 0.001, side="right") - 1])
        rows = [at_threshold(yte, p, t) for t in (0.5, t_1, t_01)]
        for r, name in zip(rows, ("default 0.5", "about 1% false positives", "about 0.1% false positives")):
            r["name"] = name
            for br in (float(y.mean()), 0.01):
                a = alerts_per_10k(r, br)
                alerts_rows.append({"variant": variant, "threshold_name": name, "threshold": r["threshold"],
                                    "precision_on_test": round(r["precision"], 4), "recall": round(r["recall"], 4),
                                    "fpr": round(r["fpr"], 5), **a})
        metrics["variants"][variant] = {"features": list(X.columns), "train_rows": int(len(Xtr)), "test_rows": int(len(Xte)),
                                        "roc_auc": round(float(roc_auc_score(yte, p)), 5),
                                        "average_precision": round(float(average_precision_score(yte, p)), 5),
                                        "train_seconds": round(time.time() - t1, 1), "thresholds": rows}
        log(f"\n== {variant}: ROC AUC {metrics['variants'][variant]['roc_auc']}, AP {metrics['variants'][variant]['average_precision']}, "
            f"trained in {metrics['variants'][variant]['train_seconds']} s")
        for r in rows:
            log(f"  {r['name']:28s} t={r['threshold']:.4f} precision {r['precision']:.4f} recall {r['recall']:.4f} "
                f"FPR {r['fpr']:.5f} (fp {r['fp']}, fn {r['fn']})")
        ax_roc.plot(fpr, tpr, label=f"{variant} (AUC {metrics['variants'][variant]['roc_auc']:.3f})", color=colours[variant])
        ax_pr.plot(rec, prec, label=variant, color=colours[variant])
    for a in alerts_rows:
        if a["base_rate"] == 0.01:
            log(f"  at 1% phishing: {a['variant']}, {a['threshold_name']}: {a['true_alerts']} true and {a['false_alerts']} "
                f"false alerts per 10,000 URLs ({a['missed_per_10k']} missed)")
    ax_roc.set(xscale="log", xlim=(1e-4, 1), xlabel="False positive rate (log scale)", ylabel="True positive rate (recall)",
               title="Phishing URL classifier: ROC")
    ax_pr.set(xlabel="Recall", ylabel="Precision", title="Phishing URL classifier: precision and recall")
    for ax in (ax_roc, ax_pr):
        ax.grid(alpha=0.3); ax.legend(frameon=False, fontsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig_roc.tight_layout(); fig_roc.savefig(out / "roc.png", dpi=150)
    fig_pr.tight_layout(); fig_pr.savefig(out / "pr.png", dpi=150)
    pd.DataFrame(alerts_rows).to_csv(out / "alerts-per-10k.csv", index=False)
    metrics["seconds"] = round(time.time() - t0, 1)
    write_json(out / "metrics.json", metrics)
    log(f"done in {metrics['seconds']} s -> {out}")


if __name__ == "__main__":
    main()
