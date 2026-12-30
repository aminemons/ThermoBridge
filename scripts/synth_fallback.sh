#!/usr/bin/env bash
# Compare the same top and age selector with each timestamp predictor.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${IMAGE:-hpretl/iic-osic-tools:latest}
"${PYTHON:-python3}" - <<'PY'
from pathlib import Path
from scripts import run_v11, run_v12
folder = Path("build/v12-synth")
run_v11.variant(folder)
run_v12.predictor(folder)
PY
docker image inspect --format '{{.Id}}' "$image"
for predictor in rtl/time_predictor.sv build/v12-synth/fixed_predictor.sv; do
    echo "$predictor"
    docker run --rm --network none --entrypoint /bin/bash -v "$PWD:/work:ro" -w /work "$image" \
        -lc "yosys -Q -p 'read_verilog -sv -DSYNTHESIS $predictor rtl/age_selector.sv build/v12-synth/thermobridge_v11.sv; synth -flatten -top thermobridge_top; check -assert; stat'"
done
