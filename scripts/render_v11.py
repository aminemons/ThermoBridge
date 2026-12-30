"""Render paired pass counts and nominal control traces from verified evidence."""

import csv
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from render_readout import BLUE, INK, WIDTH, Image, plt, render

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v11"
MODES = {
    "one": "One sample",
    "two": "Two samples",
    "three": "Three samples",
    "vary": "Jitter",
    "no_tag": "Missing tag",
    "wrong_tag": "Wrong tag",
    "bad_stamp": "Bad timestamp",
    "shift": "Delay change",
    "blind1": "Blind, one",
    "blind2": "Blind, two",
    "blind3": "Blind, three",
}


def response(archive, ax, mode):
    for arm, color, style, label in [
        ("adaptive", INK, "--", "v10"),
        ("timestamp", BLUE, "-", "v11"),
    ]:
        data = archive.read(f"s01_{mode}/189/{arm}/trace.csv")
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


def figure():
    stats = json.loads(BASE.with_suffix(".json").read_text())["summary"]["timing"]
    fig = plt.figure(figsize=(8, 4.5), layout="constrained")
    grid = fig.add_gridspec(2, 2, width_ratios=[0.95, 1.2])
    left = fig.add_subplot(grid[:, 0])
    counts = [[stats[t][k] for k in ("v10", "timestamp")] for t in MODES]
    left.imshow(counts, aspect="auto", cmap="Blues", vmin=0, vmax=68)
    for i, row in enumerate(counts):
        for j, v in enumerate(row):
            left.text(
                j,
                i,
                str(v),
                color="white" if v >= 40 else INK,
                ha="center",
                va="center",
                fontsize=10,
            )
    left.set_xticks([0, 1], ["v10", "v11"])
    left.xaxis.tick_top()
    left.set_yticks(range(len(MODES)), list(MODES.values()))
    left.tick_params(length=0)
    left.set_title("a   Passes out of 57", loc="left", fontweight="bold", fontsize=11)
    left.spines[:].set_visible(False)
    with ZipFile(BASE.with_name(BASE.name + "_raw.zip")) as z:
        for i, (mode, title) in enumerate(
            [("wrong_tag", "b   Wrong age tag"), ("blind1", "c   Both inputs missing")]
        ):
            ax = fig.add_subplot(grid[i, 1])
            response(z, ax, mode)
            ax.set_title(title, loc="left", fontweight="bold", fontsize=11)
            if i:
                ax.set_xlabel("Time from step (ms)")
            else:
                ax.legend(loc="lower right", ncol=2, fontsize=8, frameon=False)
    plt.rcParams["svg.hashsalt"] = "v11"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 4.5 / 8)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v11 acquisition timestamps")
