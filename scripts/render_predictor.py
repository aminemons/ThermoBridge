"""Render the first E20 seed at 180 mV directly from the audited archive."""

import csv
import io
import re
from pathlib import Path
from zipfile import ZipFile

from render_readout import BLUE, INK, WIDTH, Image, plt, render

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v8"


def figure():
    with BASE.with_suffix(".csv").open() as stream:
        rows = [
            r
            for r in csv.DictReader(stream)
            if r["mv"] == "180" and r["profile"].startswith("E20")
        ]
    seed = min(int(r["seed"]) for r in rows)
    fig, (heat, drive) = plt.subplots(
        2, 1, figsize=(8, 4.45), layout="constrained", sharex=True
    )
    with ZipFile(BASE.with_name(BASE.name + "_raw.zip")) as z:
        for arm, short, label, color, style in [
            ("baseline", False, "Delayed PI", "#C24C11", "--"),
            ("baseline", True, "One-sample PI", "#008062", ":"),
            ("predictor", False, "Predicted PI", BLUE, "-"),
        ]:
            case = next(
                r["case"]
                for r in rows
                if int(r["seed"]) == seed
                and r["arm"] == arm
                and bool(r["matched"]) == short
            )
            data = z.read(f"{case}/180/{arm}/trace.csv").decode()
            hold = [
                r for r in csv.DictReader(io.StringIO(data)) if r["phase"] == "hold"
            ]
            t = [round(1000 * float(r["t_s"])) - 132 for r in hold]
            heat.plot(
                t,
                [float(r["temp_c"]) for r in hold],
                style,
                color=color,
                label=label,
                lw=1.9,
            )
            drive.step(
                t,
                [int(r["duty_q8"]) * 100 / 256 for r in hold],
                where="post",
                color=color,
                ls=style,
                lw=1.7,
            )
    heat.step(
        t,
        [float(r["setpoint_c"]) for r in hold],
        where="post",
        lw=1,
        color=INK,
        label="Target",
    )
    heat.set_ylabel("Temperature (°C)")
    heat.legend(
        loc="upper center", bbox_to_anchor=(0.5, 1.3), ncol=4, frameon=False, fontsize=9
    )
    drive.set(
        ylabel="Duty (%)",
        xlabel="Time from target step (ms)",
        ylim=(-3, 105),
        xlim=(-6, 26),
    )
    for ax, letter in [(heat, "a"), (drive, "b")]:
        ax.text(0.015, 0.83, letter, transform=ax.transAxes, fontweight="bold")
        ax.grid(alpha=0.18)
        ax.spines[["right", "top"]].set_visible(False)
    plt.rcParams["svg.hashsalt"] = "v8"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=240)
    buf.seek(0)
    plt.close(fig)
    return Image(buf, width=WIDTH, height=WIDTH * 4.45 / 8)


if __name__ == "__main__":
    render(BASE, figure(), "ThermoBridge v8 delay compensation")
