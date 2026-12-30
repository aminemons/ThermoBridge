"""Plot paired v9 pass counts and a controlled delay mismatch."""

import csv
import io
import re
from pathlib import Path
from zipfile import ZipFile

from render_readout import BLUE, INK, WIDTH, Image, plt, render

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v9"


def figure():
    with BASE.with_suffix(".csv").open() as stream:
        rows = list(csv.DictReader(stream))
    fig, (left, right) = plt.subplots(1, 2, figsize=(8, 3.3), layout="constrained")
    modes = ["matched2", "matched3", "over", "over3", "under", "jitter"]
    for i, (arm, label, color) in enumerate(
        [("baseline", "PI", INK), ("predictor", "Predictor", BLUE)]
    ):
        counts = [
            sum(
                r["passed"] == "True"
                for r in rows
                if r["timing"] == mode and r["arm"] == arm and r["mv"] != "150"
            )
            for mode in modes
        ]
        bars = left.barh(
            [j + 0.36 * i for j in range(6)],
            counts,
            height=0.34,
            color=color,
            label=label,
        )
        left.bar_label(bars, padding=2, fontsize=8)
    left.set_yticks(
        [j + 0.18 for j in range(6)],
        ["2 / 2", "3 / 3", "1 / 2", "2 / 3", "3 / 2", "Vary / 2"],
    )
    left.set(
        xlim=(0, 65), xlabel="Passes out of 57", ylabel="Actual / programmed (samples)"
    )
    left.invert_yaxis()
    left.legend(
        ncol=2,
        fontsize=8,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.16),
        frameon=False,
    )
    with ZipFile(BASE.with_name(BASE.name + "_raw.zip")) as z:
        for mode, arm, label, color, style in [
            ("matched2", "baseline", "PI", INK, "--"),
            ("matched2", "predictor", "2 / 2", BLUE, "-"),
            ("over3", "predictor", "2 / 3", "#B34E15", "-."),
        ]:
            data = z.read(f"v9_01_{mode}/180/{arm}/trace.csv")
            trace = list(csv.DictReader(io.StringIO(data.decode())))[129:159]
            right.plot(
                range(-3, 27),
                [float(r["temp_c"]) for r in trace],
                color=color,
                label=label,
                ls=style,
            )
    right.step(
        range(-3, 27),
        [float(r["setpoint_c"]) for r in trace],
        where="post",
        color="gray",
        lw=1,
    )
    right.set(xlabel="Time from step (ms)", ylabel="Temperature (°C)")
    right.legend(
        ncol=3,
        fontsize=8,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.16),
        frameon=False,
        columnspacing=0.7,
    )
    for ax, letter in [(left, "a"), (right, "b")]:
        ax.text(-0.18, 1.07, letter, transform=ax.transAxes, fontweight="bold")
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="x", alpha=0.18)
        ax.set_axisbelow(True)
    plt.rcParams["svg.hashsalt"] = "v9"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 3.3 / 8)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v9 predictor robustness")
