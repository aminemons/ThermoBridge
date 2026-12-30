#!/usr/bin/env bash
# Compare the two experimental tops without technology mapping or timing claims.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${IMAGE:-hpretl/iic-osic-tools:latest}
"${PYTHON:-python3}" - <<'PY'
from pathlib import Path
from scripts import run_v10, run_v11
folder = Path("build/v11-synth")
run_v10.variant(folder)
run_v11.variant(folder)
PY
docker image inspect --format '{{.Id}}' "$image"
for top in build/v11-synth/thermobridge_{v10,v11}.sv; do
    echo "$top"
    predictor=rtl/delay_predictor.sv
    if [[ "$top" == *_v11.sv ]]; then predictor=rtl/time_predictor.sv; fi
    docker run --rm --network none --entrypoint /bin/bash -v "$PWD:/work:ro" -w /work "$image" \
        -lc "yosys -Q -p 'read_verilog -sv -DSYNTHESIS $predictor rtl/age_selector.sv $top; synth -flatten -top thermobridge_top; check -assert; stat'"
done
