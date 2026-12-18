#!/usr/bin/env bash
# Generic logic comparison only. No timing or cell library constraints.
set -euo pipefail
cd "$(dirname "$0")/.."
image=${IMAGE:-hpretl/iic-osic-tools:latest}
"${PYTHON:-python3}" -c 'from scripts.run_rtl_predictor import variant,Path; variant(Path("build/v8-synth"),3)'
docker image inspect --format '{{.Id}}' "$image"
for top in rtl/thermobridge_top.sv build/v8-synth/thermobridge_v8.sv; do
    echo "$top"
    docker run --rm --network none --entrypoint /bin/bash -v "$PWD:/work:ro" -w /work "$image" \
        -lc "yosys -Q -p 'read_verilog -sv -DSYNTHESIS rtl/delay_predictor.sv $top; synth -flatten -top thermobridge_top; check -assert; stat'"
done
