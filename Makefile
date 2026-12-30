.PHONY: doctor test-physics test-rtl simulate simulate-operating-point simulate-robustness verify-robustness sweep synth gds verify-layout figures report release-check
PYTHON ?= python3
RUN ?= results/raw/experiments/exp-20261027T135345Z-7afca8
doctor:
	$(PYTHON) scripts/doctor.py
test-physics:
	$(PYTHON) -m pytest -q tests/test_physics.py
test-rtl:
	$(PYTHON) -m pytest -q tests/test_rtl_reference.py tests/test_sensing.py tests/test_calibration.py tests/test_experiments.py tests/test_article_source.py release/tests
	$(PYTHON) scripts/run_rtl.py
simulate:
	$(PYTHON) scripts/run_experiments.py
	$(PYTHON) scripts/run_rtl_experiment.py
simulate-operating-point:
	$(PYTHON) scripts/run_rtl_study.py --protocol configs/rtl_study_v4.json
simulate-robustness:
	$(PYTHON) scripts/run_rtl_robustness.py
verify-robustness:
	$(PYTHON) scripts/run_rtl_robustness.py --verify
sweep:
	$(PYTHON) scripts/run_geometry_study.py
synth:
	$(PYTHON) scripts/run_flow.py --synth-only
gds:
	$(PYTHON) scripts/run_flow.py
verify-layout:
	$(PYTHON) scripts/release_check.py --physical-only
figures:
	$(PYTHON) scripts/make_figures.py --run $(RUN)
report:
	$(PYTHON) scripts/build_article.py
release-check:
	$(PYTHON) scripts/release_check.py

.PHONY: test-readout study-readout verify-readout
test-readout:
	$(PYTHON) -m pytest -q tests/test_readout_v6.py tests/test_study_v6.py
study-readout:
	$(PYTHON) scripts/run_rtl_readout.py --run
verify-readout:
	$(PYTHON) scripts/run_rtl_readout.py --verify

.PHONY: test-pi study-pi verify-pi
test-pi:
	$(PYTHON) -m pytest -q tests/test_pi_v7.py
study-pi:
	$(PYTHON) scripts/run_rtl_pi.py --run
verify-pi:
	$(PYTHON) scripts/run_rtl_pi.py --verify

.PHONY: test-predictor study-predictor verify-predictor
test-predictor:
	$(PYTHON) -m pytest -q tests/test_predictor.py
study-predictor:
	$(PYTHON) scripts/run_rtl_predictor.py --run
verify-predictor:
	$(PYTHON) scripts/run_rtl_predictor.py --verify

.PHONY: test-v9 study-v9 verify-v9
test-v9:
	$(PYTHON) -m pytest -q tests/test_v9.py
study-v9:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) scripts/run_v9.py --run --workers 8
verify-v9: test-v9
	$(PYTHON) scripts/run_v9.py --verify

.PHONY: test-v10 study-v10 verify-v10
test-v10:
	$(PYTHON) -m pytest -q tests/test_v10.py
study-v10:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) scripts/run_v10.py --run --workers 8
verify-v10: test-v10
	$(PYTHON) scripts/run_v10.py --verify

.PHONY: test-v11 study-v11 verify-v11
test-v11:
	$(PYTHON) -m pytest -q tests/test_v11.py
study-v11:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) scripts/run_v11.py --run --workers 8
verify-v11: test-v11
	$(PYTHON) scripts/run_v11.py --verify
.PHONY: test-v12 study-v12 verify-v12
test-v12:
	$(PYTHON) -m pytest -q tests/test_v12.py
study-v12:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) scripts/run_v12.py --run --workers 8
verify-v12: test-v12
	$(PYTHON) scripts/run_v12.py --verify
