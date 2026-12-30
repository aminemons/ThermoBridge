"""Render the v10 trial counts and the nominal three-sample dropout comparison."""

import csv
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

from render_readout import BLUE, INK, WIDTH, Image, plt, render

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v10"


def figure():
    counts = json.loads(BASE.with_suffix(".json").read_text())["summary"]["timing"]
    modes = ["one", "two", "three", "jitter", "burst", "absent"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(8, 3.25), layout="constrained")
    for i, (arm, label, color) in enumerate(
        [("fixed", "Fixed two", INK), ("adaptive", "Age-aware", BLUE)]
    ):
        values = [counts[t][arm] for t in modes]
        bars = left.barh(
            [j + 0.36 * i for j in range(6)],
            values,
            height=0.34,
            color=color,
            label=label,
        )
        left.bar_label(bars, padding=2, fontsize=8)
    left.set_yticks(
        [j + 0.18 for j in range(6)],
        ["1 sample", "2 samples", "3 samples", "Jitter", "Brief loss", "No tags"],
    )
    left.set(xlim=(0, 66), xlabel="Passes out of 57")
    left.invert_yaxis()
    with ZipFile(BASE.with_name(BASE.name + "_raw.zip")) as z:
        for mode, label, color, style in [
            ("absent", "No tags", "#B34E15", "--"),
            ("burst", "Brief loss", BLUE, "-"),
        ]:
            data = z.read(f"a01_{mode}/189/adaptive/trace.csv")
            trial = list(csv.DictReader(io.StringIO(data.decode())))[128:159]
            right.plot(
                range(-4, 27),
                [float(r["temp_c"]) for r in trial],
                color=color,
                label=label,
                ls=style,
            )
        right.step(
            range(-4, 27),
            [float(r["setpoint_c"]) for r in trial],
            where="post",
            color="gray",
            lw=1,
        )
        right.axvspan(0, 3, color=BLUE, alpha=0.12)
    right.set(xlabel="Time from step (ms)", ylabel="Temperature (°C)")
    for ax, letter in [(left, "a"), (right, "b")]:
        ax.text(-0.22, 1.07, letter, transform=ax.transAxes, fontweight="bold")
        ax.legend(
            ncol=2,
            fontsize=8,
            loc="upper center",
            bbox_to_anchor=(0.5, 1.16),
            frameon=False,
        )
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="x", alpha=0.18)
        ax.set_axisbelow(True)
    plt.rcParams["svg.hashsalt"] = "v10"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 3.25 / 8)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v10 age-aware prediction")
