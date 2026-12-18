# Propulsion prototype, Week 4: CFM56-5B4-class turbofan cycle model

One-dimensional steady design-point model of a two-spool separate-flow turbofan (27,000 lbf, BPR 5.7, OPR 32.6),
with real-gas properties, validation against published data, Monte Carlo uncertainty and first-order failure-mode checks.
Only total airflow is calibrated (to 120.1 kN takeoff thrust); everything else is published or fixed in advance.

## Run
```
pip install -r requirements.txt
python -m pytest -q            # 20 tests: balances, Week 1-3 reproduction, gas model vs Cantera, input checks
python validate.py             # calibration, validation, sensitivity, Monte Carlo (about 1 minute) -> outputs/results.json
python worked_example.py       # hand-check table
python make_figures.py         # figures in outputs/
streamlit run app.py           # interactive app (Windows: run.bat)
```
Python 3.11 or later. `cantera` is only needed for the Cantera cross-check and its test.

## Files
| File | Purpose |
|---|---|
| `cycle4.py` | Model: gas models, components, nozzles, sizing, failure modes (standard library only) |
| `app.py` | Streamlit interface: design point, operating points, validation, uncertainty, failure modes, trade study |
| `validate.py` | Calibration, benchmarks, reconciliation with Weeks 1-3, sensitivities, Monte Carlo, parametric studies |
| `worked_example.py`, `make_figures.py` | Hand-check values; all report figures |
| `tools/` | Fit of cp(T) to Cantera; independent Cantera cycle cross-check |
| `test_cycle4.py` | pytest suite |
| `outputs/` | `results.json`, figures, dossier and slides |

## Key results (variable-cp model)
Takeoff 120.1 kN, TSFC 34.1 kg/(kN h), airflow 370 kg/s, fan 1.695 m. Cruise (35 kft, M 0.8): 22.0 kN, TSFC 58.4 (+5.1 % vs published 55.6, reported as model-form bias).

## Limits
No component maps, surge model, booster or installation effects. Tt4, efficiencies and failure-mode limits are typical or assumed values, not CFM56 data.
Off-design uses a same-corrected-operating-point rule. See the dossier, Sections 9.3 and 5.5.
