# Reproduce the research snapshot

Reuse the installed image/PDK recorded in [ENVIRONMENT.md](ENVIRONMENT.md). No Docker/image/tools reinstall is needed.

## Windows, existing installation

Open PowerShell in `C:\Users\bouba\eda\ThermoBridge`:

```powershell
python scripts/container.py sync
python scripts/container.py run make test-physics test-rtl
python scripts/container.py run make simulate
python scripts/container.py fetch results/raw/experiments
```

`sync` copies scoped source to `/foss/designs/thermobridge` on the Linux filesystem, preserving unrelated designs. Physical jobs use two workers. Default sync excludes archived data/GDS; explicitly sync `reports results outputs docs README.md release` when archived evidence is needed inside the container. This is a copy, not live two-way synchronization; fetch changed outputs before committing.

## Configured Linux tool environment

```bash
make doctor
make test-physics test-rtl
make simulate
make figures
make synth             # synthesis only
make gds               # explicit, expensive full physical run
make verify-layout     # checks archived GDS/RTL/SDC hashes and physical reports
make release-check     # conditional snapshot; not all targets achieved
python3 scripts/release_check.py --strict  # intentionally fails <=2 C target
python3 scripts/release_check.py --operating-point  # checks the proposed 0.18 V point
```

`simulate` preserves the original frozen campaign. Original training is separate: `python3 scripts/tune_rtl.py`. The new bounded protocol is `python3 scripts/run_rtl_study.py`, followed by fetching `reports/rtl_study_v2.json`, `results/rtl_study`, and `python scripts/fetch_rtl_study.py` for its 46 raw runs. `make sweep` now executes 27 geometries at three conditions with selected 2 um refinements. Full physical design has not been independently rerun from a clean image; retained geometry and the separate STA recheck remain the physical evidence.

## Report on the host

```powershell
python -m pip install -r requirements-report.txt
python scripts/build_article.py
python scripts/release_check.py
```

The article generator reads archived evidence, writes `reports/thermobridge_article.pdf`, and renders README.md from `docs/article.template.md`. Edit that template for reproducible article changes. The earlier `reports/technical_report.pdf` is preserved. New runs receive new IDs; do not overwrite old measurements or select coefficients from held-out results. Host spatial-study packages are recorded in its run manifest, separately from the OSIC environment.

To run the spatial solver on the host, install `requirements-host.txt` as well. Article rendering uses a lightweight shared feature function and does not import SciPy or launch the PDE solver.

## 9 November calibration and operating-point studies

```powershell
python scripts/container.py sync
python scripts/container.py run python3 scripts/run_rtl_study.py --protocol configs/rtl_study_v3.json
python scripts/container.py run python3 scripts/run_rtl_study.py --protocol configs/rtl_study_v4.json
python scripts/container.py run python3 scripts/validate_operating_point.py
python scripts/container.py fetch reports/rtl_study_v3.json reports/rtl_study_v4.json results/rtl_study reports/operating_point_validation.json results/operating_point
python scripts/fetch_rtl_study.py --report reports/rtl_study_v3.json
python scripts/fetch_rtl_study.py --report reports/rtl_study_v4.json
python scripts/check_heating_reference.py
python scripts/release_check.py --operating-point
```

The v3 protocol uses 36 training runs and 16 paired evaluation runs. The v4 protocol uses three fixed-setting training runs and 16 paired evaluations. Its six fresh pairs compare only external heater voltage, 0.15 versus 0.18 V. Gains and calibration come from v3 training. Record the 44% increase in peak available heater power when describing the passing 0.18 V result.

`make simulate-operating-point` provides the standard entry point for the 19-run v4 study. Fetch its outputs and rebuild the article after rerunning it.

Each RTL experiment owns a separate simulator directory and XML result. Its fully qualified test module supports that isolation. The article generator supports `--refresh-figures` for regenerating the archived baseline plots. Normal report generation reuses those images and builds the current operating-point plot.

The current clean-source check exports commit `1e91b8f4308d79f3d539d2b4390815eda2a57033`. It reproduces all 540 original metric rows and baseline RTL energy/RMSE. The command below reproduces the worst fresh 0.18 V case from that extraction.

```powershell
python scripts/check_clean_rtl_case.py --report reports/rtl_study_v4.json --case v4_E03
```

Its recorded RMSE is 1.777189 C with matching energy at relative tolerance 1e-10 and absolute tolerance 1e-12. Concurrent-run checks are recorded in `reports/rtl_isolation.json`.

## Frozen v5 RTL robustness study

Run in a clean checkout with Python, cocotb and Icarus Verilog available.

```bash
make simulate-robustness
make verify-robustness
python scripts/plot_rtl_robustness.py
```

The first target runs the fixed controller at both heater supplies and writes a new evidence bundle under `results/rtl_study/`. It updates the JSON report pointer only after recording every case. The verification target audits the indexed archive and recomputes its per-case gates. The plot script uses the report environment. See the [study report](../reports/rtl_study_v5.md) and the [complete experiment table](../reports/rtl_study_v5.csv).

## Frozen v6 readout study

Use Python 3.12 with the host requirements. Audit the published data without a simulator using `make verify-readout`. For a fresh run, use a clean checkout with Icarus and cocotb. Keep the original bundle in Git so the new results can be compared with it.

```bash
make test-readout test-physics test-rtl verify-robustness
make study-readout verify-readout
python scripts/render_readout.py
```

The runner checks the digest of [the fixed protocol](../configs/rtl_study_v6.json). It starts four simulator processes by default. To resume an interrupted run at the same commit, use `python scripts/run_rtl_readout.py --resume --workers 4`. Failed attempts and complete slot markers live in `build/readout/<commit>/<case>/<mV>/<arm>/`. Each simulator owns a separate `results/raw/experiments/rtl6-*/` directory. A cache hash mismatch stops reuse. Use a fresh run to regenerate damaged evidence.

The [archive](../reports/rtl_study_v6_raw.zip) contains the trace, metrics, startup conversions, manifest and logs under each case, supply in mV and arm. [JSON](../reports/rtl_study_v6.json) records the source revision, archive hash and paired summaries. The [CSV](../reports/rtl_study_v6.csv) retains every trial. Use the report environment for the last command. It regenerates the profile figure from the CSV and typesets the [Markdown](../reports/rtl_study_v6.md) into a [PDF](../reports/rtl_study_v6.pdf). Review the text against any new results before publishing.


## Frozen v7 robust PI tuning

The [protocol](../configs/rtl_study_v7.json) defines a development-only grid search and a paired evaluation. The [selection](../configs/rtl_pi_v7.json) pins the protocol and [training scores](../reports/rtl_pi_v7_training.json). The baseline uses the original C4 coefficients. Both arms use C4 sensing. The matched column identifies delay controls, which stay outside the 40 primary cases at each voltage.

```bash
make test-pi
python scripts/tune_pi.py --check
make verify-pi
```

Verification recomputes all 3,168 development trials and checks the 204 archived RTL runs. Use `make study-pi` in a clean checkout with Icarus and cocotb to regenerate the bundle. Use `python scripts/run_rtl_pi.py --resume --workers 4` for an interrupted run at the same revision. Running `python scripts/tune_pi.py` without `--check` regenerates the committed selection and training table. Change the study version for different settings.

The [CSV](../reports/rtl_study_v7.csv) identifies each run. The [index](../reports/rtl_study_v7.json) records paired counts and the [ZIP](../reports/rtl_study_v7_raw.zip) holds traces, logs, manifests and startup records. Use `python scripts/render_pi.py` in the report environment to draw the figure and render the [report](../reports/rtl_study_v7.md) as a [PDF](../reports/rtl_study_v7.pdf).


## V8 lightweight delay predictor

The [protocol](../configs/rtl_study_v8.json) fixes the v7 gains, C4 front end, both supplies and the evaluation schedule. Run from the project root with the host toolchain.

```bash
make test-predictor verify-predictor
python scripts/run_rtl_predictor.py --emit-top build/v8-preview --delay 3
```

The second command generates a separate top from the hash-pinned release RTL and [feedback hook](../rtl/v8_feedback.svh). Compile it with [delay_predictor.sv](../rtl/delay_predictor.sv) and define SYNTHESIS to omit simulator logging. The supported delay values are 1, 2 and 3. Run `bash scripts/synth_predictor.sh` for a generic flattened logic comparison with the local IIC-OSIC Docker image. Its ID and Yosys output are in the [synthesis log](../reports/rtl_study_v8_synth.log.gz).

To regenerate the [RTL archive](../reports/rtl_study_v8_raw.zip), [CSV](../reports/rtl_study_v8.csv) and [summary](../reports/rtl_study_v8.json), run `make study-predictor` from a clean checkout. The original command was `python scripts/run_rtl_predictor.py --run --workers 8`. Replace `--run` with `--resume` to resume at the same revision. Each metrics file in a predictor slot records feedback_q6 for accepted samples. The trace preserves measured telemetry. Rows with a matched identifier are delay controls.

Use `python scripts/render_predictor.py` in the report environment to regenerate the SVG and render the [Markdown report](../reports/rtl_study_v8.md) as a [PDF](../reports/rtl_study_v8.pdf).


## V9 predictor robustness

The [frozen protocol](../configs/rtl_study_v9.json) pairs unmodified PI with the v8 predictor. The [report](../reports/rtl_study_v9.md), [table](../reports/rtl_study_v9.csv) and [index](../reports/rtl_study_v9.json) include misses. Use the host environment with Icarus and cocotb. The verification command checks both programmed delays in the fault bench and replays the [archive](../reports/rtl_study_v9_raw.zip). Successful verification confirms evidence consistency even when the performance gate fails.

```bash
make verify-v9
python scripts/render_v9.py
```

Use the report environment for the second command. For a fresh simulation use a separate clean checkout of 3c44553 and run `make study-v9` with the host environment activated. This writes new evidence under reports. To resume at that revision use `OPENBLAS_NUM_THREADS=1 python scripts/run_v9.py --resume --workers 8`. For a single case run the following from the project root.

```bash
python scripts/run_rtl_experiment.py --protocol configs/rtl_study_v9.json \
  --case v9_01_over3 --arm predictor --heater-v 0.18 \
  --kp-q14 1152 --ki-q14 48 --calibration-c 45 70
```

Each ZIP folder is case/millivolts/arm. The trace records the delivered ADC code and measured temperature. In metrics.json, case.ages repeats from interval zero, delay_samples is the maximum buffer age, programmed selects the predictor variant and feedback_q6 records its output. In the CSV, at_limit counts accepted corrections at either 6 °C bound. full_post counts full-duty commands in the 27 post-step intervals. ideal_rmse is the calculated no-anticipation reference. Reruns have new timestamps and run IDs. Compare trace bytes and feedback lists.

## V10 age-aware prediction and fallback

The [frozen v10 protocol](../configs/rtl_study_v10.json) compares a fixed two-sample predictor (`predictor`) with the experimental age input (`adaptive`). Read the [report](../reports/rtl_study_v10.md), [trial table](../reports/rtl_study_v10.csv) and [index](../reports/rtl_study_v10.json). Verification checks evidence consistency. Read `summary.matrix_pass` separately for the performance decision.

```bash
make verify-v10
python scripts/render_v10.py
```

Use the host environment with Icarus and cocotb for verification and the report environment for rendering. From a separate clean checkout of c21b55f, run `make study-v10` to regenerate all 912 slots. For an interrupted job use `OPENBLAS_NUM_THREADS=1 python scripts/run_v10.py --resume --workers 8` at the same revision. To run one adaptive case use the following command.

```bash
python scripts/run_rtl_experiment.py --protocol configs/rtl_study_v10.json \
  --case a01_burst --arm adaptive --heater-v 0.18 \
  --kp-q14 1152 --ki-q14 48 --calibration-c 45 70
```

The [archive](../reports/rtl_study_v10_raw.zip) uses case/millivolts/arm folders. Each adaptive metrics.json records age_log entries [tag, selected delay, mode] and feedback_q6 for accepted conversions. Tag 0 means metadata unavailable. Modes 0, 1 and 2 denote fallback, qualified and held. These counts in the CSV apply only to the adaptive arm. The 24 repeat checks cover a01 and a20, all six timings and both arms at 180 mV. Compare trace.csv bytes, feedback_q6 and age_log, excluding timestamps and run IDs.

Run `PYTHON=python bash scripts/synth_age.sh` to emit both tops under build/v10-synth and compare flattened generic logic using the local IIC-OSIC image. See the [log](../reports/rtl_study_v10_synth.log.gz) for its ID and Yosys version. The age-aware top includes an additional synchronous two-bit adc_age input. Compile with rtl/age_selector.sv and rtl/delay_predictor.sv and define SYNTHESIS outside simulation. External logic must supply the tag together with adc_code and adc_valid. A missing conversion must deassert adc_valid even if a previous tag is available.

## V11 acquisition timestamps and fallback

The [frozen protocol](../configs/rtl_study_v11.json) compares the v10 age-aware controller (`adaptive`) with v11 (`timestamp`). See the [report](../reports/rtl_study_v11.md), [all trials](../reports/rtl_study_v11.csv), [results](../reports/rtl_study_v11.json) and [raw evidence](../reports/rtl_study_v11_raw.zip). The audit checks evidence consistency, including paired controls. The performance decision is recorded separately as `summary.matrix_pass`.

```bash
make verify-v11
python scripts/render_v11.py
PYTHON=python bash scripts/synth_time.sh
```

Use the host environment for the first command, the report environment for the second and the local IIC-OSIC Docker image for the third. The [synthesis log](../reports/rtl_study_v11_synth.log.gz) identifies the image and tool version. The script generates both tops under build/v11-synth. Compile thermobridge_v11.sv with rtl/time_predictor.sv and rtl/age_selector.sv. Define SYNTHESIS to disable telemetry file output.

In a separate clean checkout at e42d510, run `make study-v11` to regenerate the full matrix. For an interrupted study use `OPENBLAS_NUM_THREADS=1 python scripts/run_v11.py --resume --workers 8` from the same revision. To reproduce a single case use the following command.

```bash
python scripts/run_rtl_experiment.py --protocol configs/rtl_study_v11.json \
  --case s01_wrong_tag --arm timestamp --heater-v 0.189 \
  --kp-q14 1152 --ki-q14 48 --calibration-c 45 70
```

Each ZIP directory is case/millivolts/arm. For v11, metrics.json records age_log rows [tag, selected delay, mode, sample tick, acquisition tick, stamp valid] and feedback_q6 for every accepted conversion. Mode 3 selects a timestamp, 1 a qualified tag, 2 a held tag and 0 the blended fallback with selected delay 0. For v10 the first three fields retain their v10 meanings. The CSV counts these decisions under stamped, qualified, held and fallback. Compare trace.csv bytes and both arrays for repeat runs. The [repeat subset](../reports/rtl_study_v11_repeat.zip) uses s01 and s20 at 180 mV across all eleven schedules and both arms. The current verify-v11 target also replays the independent archive and checks all metrics except run IDs.

### V11 timing interface

The ADC and controller share a synchronous 1 ms timebase. Carry the 8-bit acquisition counter value through the ADC queue with the code. Drive adc_stamp and the current sample_tick in that same domain, stable at the acceptance edge. Assert stamp_valid only for a known stamp. Tag adc_age is the independent v10 age hint, with zero meaning unknown. If the conversion itself is missing, deassert adc_valid. Raw trips and stale-conversion shutdown take precedence over prediction.

The external producer must invalidate old data before counter aliasing at 256 ticks. The timestamp input has no clock-domain synchronizer. The [simulation bridge](../tb/v11_bridge.py) models acquisition, buffering and delivery. No external timestamp hardware, CDC circuitry or queue is included in the synthesized top. The RTL rejects ages outside 1–3, and on consecutive trusted samples rejects backward stamp motion and a changed code at the same stamp. An apparently valid but incorrect stamp can still be accepted.

## V12 fixed fallback and incorrect timestamps

The [frozen protocol](../configs/rtl_study_v12.json) compares v11 (`timestamp`) and v12 (`fixed`) on identical inputs. Review the [report](../reports/rtl_study_v12.md), [paired counts](../reports/rtl_study_v12.json), [trial table](../reports/rtl_study_v12.csv), [full archive](../reports/rtl_study_v12_raw.zip) and [repeat archive](../reports/rtl_study_v12_repeat.zip).

```bash
make verify-v12
python scripts/render_v12.py
PYTHON=python bash scripts/synth_fallback.sh
```

The host verification target runs the RTL vectors and safety tests, replays the 1,976 trials and compares 52 independent repeats. Check `summary.matrix_pass` separately for the performance decision. Rendering needs the report environment. Synthesis uses the local IIC-OSIC Docker image recorded in the [log](../reports/rtl_study_v12_synth.log.gz). Use the generated build/v12-synth/thermobridge_v11.sv top with rtl/age_selector.sv and exactly one predictor. Choose rtl/time_predictor.sv for v11 or build/v12-synth/fixed_predictor.sv for v12. Define SYNTHESIS to omit file logging.

Regenerate the full study with `make study-v12` in a clean checkout of 019e839. Resume interrupted work at that revision with `OPENBLAS_NUM_THREADS=1 python scripts/run_v12.py --resume --workers 8`. Use the current branch to audit the published repeats. Their ZIP covers s01 and s20 across all 13 schedules and both arms at 180 mV. Reproduce a single case with the host Python environment.

```bash
python scripts/run_rtl_experiment.py --protocol configs/rtl_study_v12.json \
  --case s01_false_two --arm fixed --heater-v 0.189 \
  --kp-q14 1152 --ki-q14 48 --calibration-c 45 70
```

The v11 interface and ZIP paths still apply. In metrics.json, mode 0 and selected age 0 flag missing timing information. The fixed arm applies a two-sample correction in this mode. For false_two and false_three the suffix denotes true delay. The bridge subtracts or adds one tick respectively from the acquisition stamp for all 159 powered intervals. The age tag stays correct. Compare the age_log and feedback_q6 arrays, trace.csv and startup.json under case/millivolts/arm. Only the run ID may change in repeated metrics.

## Historical material

`release/` preserves an earlier desktop runner/tests. Local `release_out/` and ZIP exports predate final conditional timing and are superseded. Canonical evidence is `reports/asic/summary.json` and `reports/release_snapshot.json`. `reports/asic/manifest.json` is a failed earlier attempt. Selected earlier failure manifests/metrics are retained under `results/history/`; bulky historical traces remain local.

No gate-level power, analogue macro, fabricated sensor or completed PFE sweep is implied. See [LIMITATIONS.md](LIMITATIONS.md).

## Executed clean-source check

`python scripts/clean_reproduce.py` exports a committed Git archive into a new Linux directory in the existing container. The latest source commit is recorded in [reproduction report](../reports/reproduction/summary.json); earlier checks remain in Git history. Tests, the frozen Python campaign, real RTL loop and archived-evidence audit returned zero. `python scripts/compare_reproduction.py` compared 540 rows and baseline RTL RMSE/energy at relative tolerance 1e-10 / absolute tolerance 1e-12. `python scripts/check_clean_rtl_case.py` additionally reproduces one frozen v2 case. This is a fresh source extraction, not an independent image or full physical rerun, and not a repetition of all 46 v2 runs.
