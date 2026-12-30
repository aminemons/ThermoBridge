#!/usr/bin/env bash
# Compare the two experimental tops without technology mapping or timing claims.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${IMAGE:-hpretl/iic-osic-tools:latest}
"${PYTHON:-python3}" - <<'PY'
from pathlib import Path
from scripts import run_rtl_predictor, run_v10
folder = Path("build/v10-synth")
run_rtl_predictor.variant(folder, 2)
run_v10.variant(folder)
PY
docker image inspect --format '{{.Id}}' "$image"
for top in build/v10-synth/thermobridge_{v8,v10}.sv; do
    echo "$top"
    docker run --rm --network none --entrypoint /bin/bash -v "$PWD:/work:ro" -w /work "$image" \
        -lc "yosys -Q -p 'read_verilog -sv -DSYNTHESIS rtl/delay_predictor.sv rtl/age_selector.sv $top; synth -flatten -top thermobridge_top; check -assert; stat'"
done
