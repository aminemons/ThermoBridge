"""Plot the complete training grid and primary RTL comparisons."""

import csv
import io
import json
import re
from pathlib import Path

from render_readout import BLUE, INK, WIDTH, Image, plt, render

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v7"


def figure():
    scores = json.loads(BASE.with_name("rtl_pi_v7_training.json").read_text())["scores"]
    with BASE.with_suffix(".csv").open() as stream:
        rows = list(csv.DictReader(stream))
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.1), layout="constrained")
    ax = axes[0]
    xs, ys = (sorted({r[key] for r in scores}) for key in ("kp", "ki"))
    counts = {(r["kp"], r["ki"]): len(r["metrics"]) - r["rank"][1] for r in scores}
    ax.imshow(
        [[counts[x, y] for x in xs] for y in ys],
        origin="lower",
        cmap="Blues",
        vmin=0,
        vmax=16,
    )
    for (x, y), n in counts.items():
        ax.text(
            xs.index(x),
            ys.index(y),
            str(n),
            ha="center",
            va="center",
            fontsize=8,
            color="white" if n >= 9 else INK,
        )
    ax.scatter(
        xs.index(scores[0]["kp"]),
        ys.index(scores[0]["ki"]),
        s=240,
        marker="s",
        linewidth=2,
        facecolors="none",
        edgecolors="#d55e00",
    )
    ax.set_xticks(range(len(xs)), xs, rotation=60, fontsize=8)
    ax.set_yticks(range(len(ys)), ys, fontsize=8)
    ax.set(
        xlabel="Proportional gain (Q14)",
        ylabel="Integral gain per sample (Q14)",
        title="a   Development passes out of 24",
    )
    ax = axes[1]
    for mv, marker, color in [("150", "o", BLUE), ("180", "^", "#d55e00")]:
        pairs = {
            a: {
                r["case"]: float(r["rmse"])
                for r in rows
                if not r["matched"] and r["arm"] == a and r["mv"] == mv
            }
            for a in ("baseline", "tuned")
        }
        keys = sorted(pairs["baseline"])
        ax.scatter(
            [pairs["baseline"][k] for k in keys],
            [pairs["tuned"][k] for k in keys],
            s=37,
            facecolors="none",
            edgecolors=color,
            marker=marker,
            label=f"{int(mv) / 1000:.2f} V",
        )
    lo, hi = ax.get_xlim(), ax.get_ylim()
    bounds = [min(lo[0], hi[0]), max(lo[1], hi[1])]
    ax.plot(bounds, bounds, color=INK, ls="--", lw=0.9)
    ax.axvline(2, color="grey", ls=":")
    ax.axhline(2, color="grey", ls=":")
    ax.set(
        xlim=bounds,
        ylim=bounds,
        aspect="equal",
        xlabel="Baseline hold RMSE (°C)",
        ylabel="Tuned hold RMSE (°C)",
        title="b   Matched RTL trials",
    )
    ax.legend(frameon=False, loc="upper left")
    plt.rcParams["svg.hashsalt"] = "pi-v7"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 4.1 / 9)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v7 robust PI study")
