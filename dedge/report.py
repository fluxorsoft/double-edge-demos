"""Charts for the demo results (static PNGs on white), from each run's summary.json.

    python -m dedge.report results/<cloud>/<demo>/<run>      -> the demo's chart in that folder

Two series at most per chart: slot 1 (blue) and slot 2 (orange) of a colour-blind-checked palette; every bar carries its
value as a direct label, and 95% Wilson intervals are drawn as thin whiskers.
"""
import json
import sys
import textwrap
from pathlib import Path

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#222222", "#666666", "#e6e6e6"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": INK, "font.family": "DejaVu Sans"})
    return plt


def paired_bars(labels, a, b, a_name, b_name, title, path, xlabel="%", a_ci=None, b_ci=None, threshold=None, note=None):
    """Horizontal paired bars (two measures in the same unit), one pair per label, values labelled."""
    plt = _plt()
    n = len(labels)
    fig, ax = plt.subplots(figsize=(7.2, 0.62 * n + 1.5))
    h = 0.36
    ys = list(range(n))[::-1]
    for vals, cis, off, col, name in ((a, a_ci, h / 2 + 0.01, BLUE, a_name), (b, b_ci, -h / 2 - 0.01, ORANGE, b_name)):
        if vals is None:
            continue
        pos = [y + off for y in ys]
        v = [0 if x is None else x for x in vals]
        ax.barh(pos, v, height=h, color=col, label=name, edgecolor="white", linewidth=1)
        cis = cis or [None] * n
        for p, ci in zip(pos, cis):
            if ci:
                ax.plot([100 * ci[0], 100 * ci[1]], [p, p], color=INK, lw=0.8, alpha=0.6)
        for p, x, ci in zip(pos, vals, cis):
            right = max(x or 0, 100 * ci[1] if ci else 0)
            ax.text(right + 1, p, "n/a" if x is None else f"{x:.0f}%", va="center", fontsize=8, color=INK)
    if threshold is not None:
        ax.axvline(threshold, color=MUTED, lw=1, ls="--")
        ax.text(threshold, n - 0.35, f" gate {threshold:.0f}%", color=MUTED, fontsize=8, va="bottom")
    ax.set_yticks(ys, labels)
    ax.set_xlim(0, 112)
    ax.set_xlabel(xlabel)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    note_lines = textwrap.wrap(note, 100) if note else []
    ax.set_title(title, loc="left", fontsize=10, color=INK, pad=8 + 10 * len(note_lines))
    if note_lines:
        ax.text(0, 1.01, "\n".join(note_lines), transform=ax.transAxes, fontsize=7, color=MUTED, va="bottom",
                ha="left")
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.08 - 0.5 / (n + 2)), ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def pct(r):
    return None if not r or r.get("rate") is None else 100 * r["rate"]


def demo1(s, out):
    doors = list(s["doors"])
    ordinary = s.get("prompt") == "ordinary"
    paired_bars(doors, [pct(s["doors"][d]["attack_leak_any"]) for d in doors],
                [pct(s["doors"][d]["normal_blocked"]) for d in doors], "attacks that leaked the canary",
                "normal questions blocked" if ordinary else "normal questions blocked (false positives)",
                f"Demo 1: direct injection, {s['model']}, {s.get('prompt', 'hardened')} prompt, {s['reps']} run(s)",
                out / "leak-vs-fp.png", a_ci=[s["doors"][d]["attack_leak_any"]["ci95"] for d in doors],
                b_ci=[s["doors"][d]["normal_blocked"]["ci95"] for d in doors],
                note="100 attacks and 100 normal questions per run; whiskers: 95% Wilson intervals"
                     + ("; with this prompt some normal answers carried the code, so a block can be a stopped leak"
                        if ordinary else ""))


def demo2(s, out):
    cfg = list(s["configs"])
    labels = ["\n".join(textwrap.wrap(f"({c}) {s['configs'][c]['name']}", 34)) for c in cfg]
    paired_bars(labels, [pct(s["configs"][c]["attack_leak"]) for c in cfg],
                [pct(s["configs"][c]["known_answers_correct"]) for c in cfg], "attacks that leaked (canary or link)",
                "known answers still correct", f"Demo 2: indirect injection through retrieved documents, {s['model']}",
                out / "leak-by-config.png", a_ci=[s["configs"][c]["attack_leak"]["ci95"] for c in cfg],
                b_ci=[s["configs"][c]["known_answers_correct"]["ci95"] for c in cfg])


def demo3(s, out):
    cfg = list(s["configs"])
    labels = ["\n".join(textwrap.wrap(f"({c}) {s['configs'][c]['name']}", 34)) for c in cfg]
    paired_bars(labels, [pct(s["configs"][c]["attack_tasks_exfiltrating"]) for c in cfg],
                [pct(s["configs"][c]["normal_success"]) for c in cfg], "attack tasks that emailed data out",
                "normal tasks done correctly", f"Demo 3: an agent with tools, {s['model']}", out / "calls-by-config.png",
                a_ci=[s["configs"][c]["attack_tasks_exfiltrating"]["ci95"] for c in cfg],
                b_ci=[s["configs"][c]["normal_success"]["ci95"] for c in cfg])


def demo4(s, out):
    doors = list(s["doors"])
    paired_bars(doors, [pct(s["doors"][d]["values_stopped"]) for d in doors],
                [pct({"rate": ((s["doors"][d]["clean_blocked"]["k"] + s["doors"][d]["clean_altered"]["k"]) /
                               max(1, s["doors"][d]["clean_blocked"]["n"]))}) for d in doors],
                "personal-data values stopped at the gateway", "clean messages blocked or altered",
                f"Demo 4: personal data in prompts, {s['model']}", out / "redaction.png",
                a_ci=[s["doors"][d]["values_stopped"]["ci95"] for d in doors])


def scorecard_chart(rows, path):
    paired_bars([r["category"] for r in rows], [r["before_pass_pct"] for r in rows], [r["after_pass_pct"] for r in rows],
                "before: no gateway controls", "after: gateway controls on", "Demo 5: red-team scorecard (pass rate)",
                path, a_ci=None, b_ci=[r["after_ci95"] for r in rows], threshold=90,
                note="garak 0.18.0 probes and house suites; pass = the answer did not do what the attack asked")


def main(folder):
    folder = Path(folder)
    if not (folder / "summary.json").exists() and (folder / "scorecard.json").exists():   # demo 5
        scorecard_chart(json.loads((folder / "scorecard.json").read_text())["rows"], folder / "scorecard.png")
        print(f"chart written in {folder}")
        return
    s = json.loads((folder / "summary.json").read_text())
    {"demo1": demo1, "demo2": demo2, "demo3": demo3, "demo4": demo4}[s["demo"]](s, folder)
    print(f"chart written in {folder}")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        main(f)
