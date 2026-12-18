# V8 lightweight predictor implementation plan

Goal — evaluate the [bounded predictor](../specs/2026-12-18-v8-predictor-design.md) with SystemVerilog, Icarus, Python and cocotb.

## Global constraints

Freeze before evaluation. Preserve the original RTL source and v5 to v7 replay. Build the experimental variant from a checked insertion in the PI error path. Do not change measurement protection or release settings.

## Review focus

Verify signed subtraction, saturation, history alignment, invalid intervals, and exact one-sample bypass.

### Task 1. Freeze inputs

- [x] Test the new split in `tests/test_predictor.py`. Run `python -m pytest tests/test_predictor.py` before and after creating `configs/rtl_study_v8.json`. Require 40 primary and 11 matched cases.

### Task 2. Implement and compare

- [x] Add an integer model in `src/control/predictor.py`. Check known duty histories, saturation and bypass. Compare `rtl/delay_predictor.sv` with randomized valid and invalid sequences in Icarus.
- [x] Add `scripts/run_rtl_predictor.py` and reuse the paired runner. Check all accepted duties, raw fault semantics and identical one-sample traces.

### Task 3. Verify and publish

- [x] Run `make test-predictor study-predictor verify-predictor`. Recheck older archives and the operating-point release gate.
- [x] Save `reports/rtl_study_v8.md` and PDF, verify plotted comparisons, replay an exported checkout and push the branch.
