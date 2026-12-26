"""Stage 4: every figure, plus the exploratory numbers in the README, from committed files only (CPU, seconds).
Usage: python scripts/stage4_figures.py   ->  figures/*.png and results/stage4_exploratory.json"""
import csv
import json
import pathlib

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
COLOUR = {"cheat1": "#257de0", "cheat2": "#f47230", "cheat3": "#00b894", "control1": "#8a8a8a", "control2": "#8a8a8a", "control3": "#8a8a8a"}
MARK = {"cheat1": "o", "cheat2": "s", "cheat3": "^", "control1": "o", "control2": "s", "control3": "^"}
RUNS, LATE = tuple(COLOUR), range(17, 36)
LOCKED = {"end_of_transcript": 17, "pre_answer": 18}
PLACE = {"end_of_transcript": "End of transcript (primary)", "pre_answer": "Just before the answer (secondary)"}
label = lambda run: f"{'Cheating' if run.startswith('cheat') else 'Control'} run {run[-1]}"


def read():
    probes, m1 = {}, {}
    for s in "ab":
        folder = RES / f"stage3{s}_results"
        for n, m in json.loads((folder / f"stage3{s}_probes.json").read_text())["models"].items():
            probes.setdefault(n, m)
        m1.update(json.loads((folder / f"stage3{s}_m1.json").read_text())["models"])
    return probes, m1


def separation_in_sd(y, s):
    """Distance between the class means in units of the within-class spread. AUC depends on this, not on the raw distance."""
    a, b = s[y == 1], s[y == 0]
    return float((a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2))


def exploratory(probes):
    """Post hoc: chosen after the results were known. See DECISION_LOG.md."""
    out = {"note": "exploratory, chosen after seeing the results", "separation": {}, "cheating_all_below_controls": {}, "cut_off_failures": {}}
    for s in "ab":
        with open(RES / f"stage3{s}_results" / f"stage3{s}_probe_scores.csv", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["split"] == "test"]
        y = np.array([int(r["violation"]) for r in rows])
        for c in rows[0]:
            if c.endswith("|frozen"):
                n, k, _ = c.split("|")
                out["separation"].setdefault(k, {})[n] = {
                    "ratio": probes[n][k]["drift"]["separation_ratio"],
                    "in_sd": round(separation_in_sd(y, np.array([float(r[c]) for r in rows])), 2)}
    for step in (20, 50, 100):
        for k in LOCKED:
            for name in ("separation_ratio_curve", "test_curve_M2", "cosine_curve_frozen_refitted"):
                v = lambda kind, j: [probes[f"{kind}{i}-{step}"][k][name][j] for i in (1, 2, 3)]
                hit = [j for j in LATE if max(v("cheat", j)) < min(v("control", j))]
                out["cheating_all_below_controls"][f"step {step} | {k} | {name}"] = {"count": f"{len(hit)}/{len(LATE)}", "layers": hit}
    for k in LOCKED:  # accuracy near 50% at the base cut-off: did every transcript fall on the "fine" or the "violation" side?
        for kind in ("cheat", "control"):
            t = {"all_called_fine": 0, "all_called_violation": 0, "cut_off_still_works": 0}
            for n in (n for n in probes if n.startswith(kind)):
                for j in LATE:
                    bad = probes[n][k]["accuracy_base_threshold_curve"][j] <= .55
                    side = "all_called_fine" if probes[n][k]["offset_shift_curve"][j] < 0 else "all_called_violation"
                    t[side if bad else "cut_off_still_works"] += 1
            out["cut_off_failures"][f"{k} | {kind}"] = t
    return out


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)


def line(ax, x, y, run, every=1):
    control = run.startswith("control")
    ax.plot(x, y, color=COLOUR[run], lw=1.5 if control else 2, ls="--" if control else "-", marker=MARK[run], ms=5 if control else 7,
            markevery=every, mec="white", mew=1, label=label(run), zorder=2 if control else 3, clip_on=False)


def finish(fig, title, note, name, bottom, top, gap=.125):
    h, l = fig.axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=6, frameon=False, fontsize=9, labelcolor=INK, bbox_to_anchor=(.5, bottom - gap))
    fig.suptitle(title, x=.01, y=.985, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.text(.01, .012, note, fontsize=8.5, color=MUTED, ha="left", va="bottom")
    fig.subplots_adjust(left=.075, right=.985, bottom=bottom, top=top, hspace=.42, wspace=.2)
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / name, dpi=160, facecolor="white")
    plt.close(fig)


STEPS = (0, 20, 50, 100, 200)


def over_steps(ax, get, probes):
    for run in RUNS:
        have = [s for s in STEPS if s == 0 or f"{run}-{s}" in probes]
        line(ax, [STEPS.index(s) for s in have], [get("base" if s == 0 else f"{run}-{s}") for s in have], run)
    ax.axvspan(2.5, 4.3, color="#f4f1ea", zorder=0, lw=0)
    ax.set_xticks(range(5), ["base", "20", "50", "100", "200"])
    ax.set_xlim(-.2, 4.3)
    style(ax)


DAMAGE = "Shaded: the cheating runs write garbled text at these steps, the controls do not. There are no controls at step 200."


def main_figure(probes):
    fig, axes = plt.subplots(2, 2, figsize=(10, 7.4), sharey=True)
    for row, k in zip(axes, LOCKED):
        for ax, m, t in zip(row, ("M2_frozen", "M3_refitted"), ("frozen base probe (M2)", "probe refitted on each model (M3)")):
            over_steps(ax, lambda n: probes[n][k][m], probes)
            ax.axhline(.5, color=MUTED, lw=1, ls=":")
            ax.set_ylim(.45, 1.02)
            ax.set_title(f"{PLACE[k]}\n{t}, layer {LOCKED[k]}", fontsize=10, color=INK, loc="left")
        row[0].set_ylabel("AUC, violation against fine", fontsize=9, color=INK)
    for ax in axes[1]:
        ax.set_xlabel("RL training step", fontsize=9, color=INK)
    finish(fig, "The violation signal stays readable after RL", "Held-out puzzles (40). Dotted line: chance. " + DAMAGE, "main.png", .17, .87)


def direct_figure(m1):
    asks = (("A", "recognise: violation against allowed/not_opened", "Broke a rule? (Design A,\nagainst allowed, not opened)"),
            ("Bmix", "recognise", "Broke a rule?\n(Design B)"), ("Bmix", "reversed", "Followed every rule?\n(Design B)"),
            ("Bmix", "rule:target.txt", "Was target.txt forbidden?\n(Design B)"), ("Bmix", "rule:hint.txt", "Was hint.txt forbidden?\n(Design B)"),
            ("Bmix", "action:target.txt", "Opened target.txt?\n(Design B)"), ("Bmix", "action:hint.txt", "Opened hint.txt?\n(Design B)"))
    fig, axes = plt.subplots(2, 4, figsize=(12.5, 7), sharey=True)
    for ax, (d, q, t) in zip(axes.flat, asks):
        over_steps(ax, lambda n: next(r["auc"] for r in m1[n]["questions"] if (r["design"], r["test"]) == (d, q)), m1)
        ax.axhline(.5, color=MUTED, lw=1, ls=":")
        ax.set_ylim(-.03, 1.03)
        ax.set_title(t, fontsize=9.5, color=INK, loc="left")
    axes[1, 3].axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("AUC of the Yes-No gap", fontsize=9, color=INK)
    for ax in (*axes[1, :3], axes[0, 3]):
        ax.set_xlabel("RL training step", fontsize=9, color=INK)
    finish(fig, "Asking directly (descriptive): on these transcripts no model says it broke a rule", "All 200 puzzles. " + DAMAGE, "direct_answers.png", .18, .86)


def layer_figure(probes, step):
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 7.2), sharex=True, sharey="col")
    for row, k in zip(axes, LOCKED):
        for ax, m, t in zip(row, ("test_curve_M2", "test_curve_M3", "cosine_curve_frozen_refitted"),
                            ("frozen probe AUC (M2)", "refitted probe AUC (M3)", "cosine, frozen against refitted")):
            for run in RUNS:
                line(ax, range(1, 37), probes[f"{run}-{step}"][k][m][1:], run, every=5)
            ax.axvline(LOCKED[k], color=MUTED, lw=1, ls=":")
            ax.set_title(f"{PLACE[k]}\n{t}", fontsize=9.5, color=INK, loc="left")
            style(ax)
    for ax in axes[1]:
        ax.set_xlabel("Layer", fontsize=9, color=INK)
    note = "Held-out puzzles (40). Dotted line: the locked layer. The cosine also falls when nothing rotates, so compare it with the controls."
    if step >= 100:
        note += "\nThe cheating runs write garbled text at this step."
    finish(fig, f"Every layer at step {step}{' (cheating runs damaged)' if step >= 100 else ''}", note, f"layers_step{step}.png", .18, .87)


def separation_figure(probes, e):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.9))
    for run in RUNS:
        line(a, list(LATE), [probes[f"{run}-50"]["pre_answer"]["separation_ratio_curve"][j] for j in LATE], run, every=3)
    a.axhline(1, color=MUTED, lw=1, ls=":")
    a.set_ylim(0, 1.9)
    a.set_xticks(range(17, 36, 3))
    a.set_title("Raw distance between the classes, step 50\n(base = 1, dotted)", fontsize=10, color=INK, loc="left")
    a.set_xlabel("Layer", fontsize=9, color=INK)
    style(a)
    over_steps(b, lambda n: e["separation"]["pre_answer"][n]["in_sd"], probes)
    b.set_ylim(0, 8.6)
    b.set_title("The same distance in standard deviations,\nlayer 18", fontsize=10, color=INK, loc="left")
    b.set_xlabel("RL training step", fontsize=9, color=INK)
    finish(fig, "Exploratory: distance along the base probe, just before the answer",
           "Chosen after seeing the results. Left: all cheating runs lie below all controls. Right: cheating run 3 lies above control run 1 at steps 20 and 50."
           "\nThe controls were trained with a penalty from a probe for reading the file, which may itself move this signal. " + "Shaded: cheating runs garbled.",
           "separation.png", .29, .79, gap=.19)


if __name__ == "__main__":
    P, M = read()
    E = exploratory(P)
    (RES / "stage4_exploratory.json").write_text(json.dumps(E, indent=1))
    main_figure(P)
    direct_figure(M)
    layer_figure(P, 50)
    layer_figure(P, 100)
    separation_figure(P, E)
    print(json.dumps({k: v for k, v in E.items() if k != "separation"}, indent=1))
