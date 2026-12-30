"""Plot paired outcomes and the effect of a coherent stamp offset."""

import csv
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from render_readout import BLUE, INK, WIDTH, Image, plt, render
from render_v11 import MODES

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v12"


def response(ax, archive, pairs, title):
    for (case, arm, label), color, style in zip(
        pairs, (INK, BLUE), ("--", "-"), strict=True
    ):
        data = archive.read(f"s01_{case}/189/{arm}/trace.csv")
        trace = list(csv.DictReader(io.StringIO(data.decode())))[128:159]
        ax.plot(
            range(-4, 27),
            [float(r["temp_c"]) for r in trace],
            color=color,
            label=label,
            ls=style,
            lw=1.6,
        )
    ax.step(
        range(-4, 27),
        [float(r["setpoint_c"]) for r in trace],
        where="post",
        color="gray",
        lw=1,
    )
    ax.set(ylabel="Temperature (°C)", xlim=(-4, 26))
    ax.grid(alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(title, loc="left", fontweight="bold", fontsize=11)
    ax.legend(loc="lower right", ncol=2, fontsize=8, frameon=False)


def figure():
    stats = json.loads(BASE.with_suffix(".json").read_text())["summary"]["timing"]
    modes = {**MODES, "false_two": "2 read as 3", "false_three": "3 read as 2"}
    counts = [[stats[t][k] for k in ("v11", "fixed")] for t in modes]
    fig = plt.figure(figsize=(8, 4.7), layout="constrained")
    grid = fig.add_gridspec(2, 2, width_ratios=[0.85, 1.3])
    left = fig.add_subplot(grid[:, 0])
    left.imshow(counts, aspect="auto", cmap="Blues", vmin=0, vmax=60)
    for i, row in enumerate(counts):
        for j, v in enumerate(row):
            left.text(
                j,
                i,
                str(v),
                color="white" if v >= 38 else INK,
                ha="center",
                va="center",
                fontsize=10,
            )
    left.set_xticks([0, 1], ["v11", "v12"])
    left.xaxis.tick_top()
    left.set_yticks(range(len(modes)), list(modes.values()))
    left.tick_params(length=0)
    left.set_title("a   Passes out of 57", loc="left", fontweight="bold", fontsize=11)
    left.spines[:].set_visible(False)
    with ZipFile(BASE.with_name(BASE.name + "_raw.zip")) as z:
        response(
            fig.add_subplot(grid[0, 1]),
            z,
            [("blind1", "timestamp", "v11"), ("blind1", "fixed", "v12")],
            "b   No timing data, age one",
        )
        lower = fig.add_subplot(grid[1, 1])
        response(
            lower,
            z,
            [("two", "fixed", "Correct"), ("false_two", "fixed", "Offset")],
            "c   v12, age two",
        )
        lower.set_xlabel("Time from step (ms)")
    plt.rcParams["svg.hashsalt"] = "v12"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 4.7 / 8)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v12 fixed fallback")
