"""Calibration, validation, error analysis and parametric studies for the Week 4 dossier.

Run:  python validate.py
Writes outputs/results.json (every number quoted in the dossier) and prints a summary.
Figures are drawn by make_figures.py from that JSON.

Protocol (kept strictly separate so that validation is not circular)
-------------------------------------------------------------------
CALIBRATED  : total airflow m_ref is scaled until takeoff thrust equals the published 5B4 rating.
              Nothing else is tuned.
INPUTS      : published cycle data (BPR, OPR, N1, N2) and typical-practice values stated in the
              dossier (efficiencies, losses, Tt4, bleed). None is adjusted to improve a result.
PREDICTED   : takeoff TSFC, airflow, fan diameter, cruise TSFC and cruise thrust. These are compared
              with published data that were not used for calibration.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cycle4 as c4
from cycle4 import Engine, Flight, solve, failure_modes, percent_error

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
os.makedirs(OUT, exist_ok=True)

GAS = "variable"
FT35K = 10668.0                          # 35,000 ft in metres
TO_THRUST_5B4 = 120.1                    # kN, EASA TCDS E.003 via UK CAA TCDS (27,000 lbf)
LB2KGKN = c4.LB_PER_LBF_H_TO_KG_KN_H     # 101.97

PUBLISHED = {
    "airflow_lo": 368.0, "airflow_hi": 439.0,                 # kg/s, family range (Wikipedia, 811-968 lb/s)
    "tsfc_to_lo": 0.3266 * LB2KGKN, "tsfc_to_hi": 0.3536 * LB2KGKN,   # kg/(kN h)
    "fan_d": 68.3 * 0.0254,                                    # m, Purdue (68.3 in)
    "tsfc_cr": 0.545 * LB2KGKN,                                # kg/(kN h), 5B4 cruise (Wikipedia)
    "cruise_thrust_5B1": 5840 * c4.N_PER_LBF / 1000,           # kN, Purdue max cruise thrust for 5B1
    "to_thrust_5B1": 30000 * c4.N_PER_LBF / 1000,
}

# Published and typical-practice inputs for the final design
BASE = Engine(m_ref=300.0, bpr=5.7, opr=32.6, fpr=1.70, tt4=1550.0,
              eta_fan=0.92, eta_hpc=0.90, eta_hpt=0.91, eta_lpt=0.93, eta_b=0.995, eta_m=0.99,
              pi_inlet=0.99, pi_burner=0.95, pi_duct=0.98, cv=0.985, bleed=0.06,
              m2=0.55, kb=0.96, nu=0.32, n1_rpm=5000.0, n2_rpm=14460.0)


def calibrate(eng: Engine, gas=GAS, target=TO_THRUST_5B4) -> Engine:
    """Scale airflow so that sea-level-static thrust equals the target (thrust is linear in m)."""
    r = solve(eng, Flight(), gas)
    return replace(eng, m_ref=eng.m_ref * target / r["thrust"])


DESIGN = calibrate(BASE)
POINTS = {"Takeoff (SLS)": Flight(0, 0.0), "Climb (5 km, M 0.50)": Flight(5000, 0.5),
          "Cruise (35 kft, M 0.80)": Flight(FT35K, 0.8)}


def brief(r):
    keys = ["m", "thrust", "thrust_core", "thrust_byp", "ram_drag", "tsfc", "specific_thrust", "m_fuel",
            "eta_th", "eta_p", "eta_o", "tt4_used", "tt3", "tt13", "tt45", "tt5", "pt3", "pt4", "pt45",
            "pt5", "npr_core", "npr_byp", "A9", "A8", "D_fan", "D9", "f_burner", "phi_equivalence",
            "w_fan", "w_hpc", "w_hpt", "w_lpt", "m_core", "m_byp", "m_bleed", "m_gas"]
    d = {k: r[k] for k in keys}
    d["core_choked"], d["byp_choked"] = r["core_choked"], r["byp_choked"]
    d["ambient"] = r["ambient"]
    d["stations"] = r["stations"]
    return d


# ----------------------------------------------------------------------------------------------
def design_and_benchmarks(res):
    pts = {n: solve(DESIGN, fl, GAS) for n, fl in POINTS.items()}
    res["design_inputs"] = {k: getattr(DESIGN, k) for k in DESIGN.__dataclass_fields__}
    res["points"] = {n: brief(r) for n, r in pts.items()}
    to, cr = pts["Takeoff (SLS)"], pts["Cruise (35 kft, M 0.80)"]

    cr_ref = PUBLISHED["cruise_thrust_5B1"] * TO_THRUST_5B4 / PUBLISHED["to_thrust_5B1"]
    rows = []

    def band(name, value, lo, hi, basis, tol):
        mid = 0.5 * (lo + hi)
        inside = lo <= value <= hi
        err = percent_error(value, mid)
        ok = inside or abs(err) <= tol
        rows.append({"quantity": name, "model": value, "pub_lo": lo, "pub_hi": hi, "error_pct_vs_mid": err,
                     "inside_band": inside, "tolerance_pct": tol, "pass": ok, "basis": basis})

    band("Total airflow at takeoff (kg/s)", to["m"], PUBLISHED["airflow_lo"], PUBLISHED["airflow_hi"],
         "Family range 368 to 439 kg/s; not used in calibration", 10)
    band("Takeoff TSFC (kg/(kN h))", to["tsfc"], PUBLISHED["tsfc_to_lo"], PUBLISHED["tsfc_to_hi"],
         "Family range 0.3266 to 0.3536 lb/(lbf h); not used in calibration", 5)
    band("Fan diameter (m)", to["D_fan"], PUBLISHED["fan_d"], PUBLISHED["fan_d"],
         "68.3 in, Purdue; sizing uses typical M2 = 0.55, not tuned", 5)
    band("Cruise TSFC (kg/(kN h))", cr["tsfc"], PUBLISHED["tsfc_cr"], PUBLISHED["tsfc_cr"],
         "0.545 lb/(lbf h), CFM56-5B4 at 35 kft, M 0.80; no tuning of Tt4", 10)
    band("Cruise thrust (kN)", cr["thrust"], cr_ref, cr_ref,
         "5B1 max cruise thrust 5,840 lbf scaled by 27,000/30,000 lbf; indirect", 10)
    res["benchmarks"] = rows
    res["fan_d_vs_m2"] = [{"m2": m2, "d_fan": solve(replace(DESIGN, m2=m2), Flight(), GAS)["D_fan"]}
                          for m2 in (0.45, 0.50, 0.55, 0.60, 0.65)]
    res["published"] = PUBLISHED
    res["cruise_thrust_ref_scaled"] = cr_ref
    res["design_engine_summary"] = {"m_ref_calibrated": DESIGN.m_ref}
    return pts


# ----------------------------------------------------------------------------------------------
def gas_model_comparison(res):
    out = {}
    for n in ("Takeoff (SLS)", "Cruise (35 kft, M 0.80)"):
        fl = POINTS[n]
        out[n] = {g: {k: solve(DESIGN, fl, g)[k] for k in ("thrust", "tsfc", "m_fuel", "tt3", "tt5", "A9")}
                  for g in ("constant", "variable")}
    # Cantera numbers are produced by tools/crosscheck_cantera.py and merged if cantera is installed
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
        import crosscheck_cantera as cc
        for n in out:
            r = solve(DESIGN, POINTS[n], cc.CanteraGas())
            out[n]["cantera"] = {k: r[k] for k in ("thrust", "tsfc", "m_fuel", "tt3", "tt5", "A9")}
    except Exception as exc:      # cantera not installed: keep the rest
        out["note"] = f"Cantera cross-check skipped: {exc}"
    res["gas_model"] = out


# ----------------------------------------------------------------------------------------------
def reconciliation(res):
    rec = {}
    # Week 1: constant-property turbojet, ideal nozzle expansion (formulas as in the Week 1 report)
    R, cp, g, Q = 287.0, 1005.0, 1.4, 43.1e6

    def tj(opr, tit, M, T0, P0, ec=.87, et=.90, eb=.99, em=.99, pd=.98, pb=.96, pn=.98):
        a = math.sqrt(g * R * T0); V0 = M * a
        tt0 = T0 * (1 + .2 * M * M); pt0 = P0 * (1 + .2 * M * M) ** 3.5
        pt2 = pt0 * pd; tt2 = tt0
        pt3 = opr * pt2; tt3 = tt2 * (1 + (opr ** ((g - 1) / g) - 1) / ec)
        f = (cp * tit - cp * tt3) / (eb * Q - cp * tit)
        pt4 = pb * pt3
        dT = cp * (tt3 - tt2) / (em * (1 + f) * cp)
        tt5 = tit - dT
        pt5 = pt4 * (1 - dT / (et * tit)) ** (g / (g - 1))
        pt9 = pn * pt5
        ts9 = tt5 * (P0 / pt9) ** ((g - 1) / g)
        v9 = math.sqrt(2 * cp * (tt5 - ts9))
        F = (1 + f) * v9 - V0
        ke = ((1 + f) * v9 ** 2 - V0 ** 2) / 2
        eth = ke / (f * Q)
        ep = F * V0 / ke
        return {"Fs": F, "tsfc": f / F * 1e6, "eta_th": eth, "eta_p": ep, "V9": v9, "f": f}

    w1 = {"SLS": tj(12, 1450, 0, 288.15, 101325), "M0.85": tj(12, 1450, 0.85, 216.65, 22632)}
    w1_rep = {"SLS": {"Fs": 862, "tsfc": 23.2, "eta_th": 0.423, "V9": 845, "f": 0.0200},
              "M0.85": {"Fs": 777, "tsfc": 28.5, "eta_th": 0.509, "eta_p": 0.402, "V9": 1005, "f": 0.0221}}
    rec["week1"] = {"model": w1, "reported": w1_rep}

    # Week 2: same inputs as the Week 2 report, constant gas, Tt4 held at 1650 K at every point
    e2 = Engine(m_ref=300, bpr=5.4, opr=32, fpr=1.7, tt4=1650, eta_fan=.90, eta_hpc=.88, eta_hpt=.90,
                eta_lpt=.92, cv=.97, bleed=0, m2=.5, kb=1, nu=.32)
    flights2 = {"SLS": Flight(0, 0), "Climb": Flight(5000, .5, tt4=1650), "Cruise": Flight(11000, .8, tt4=1650)}
    w2_rep = {"SLS": {"thrust": 102.41, "tsfc": 41.86}, "Climb": {"thrust": 45.16, "tsfc": 65.68},
              "Cruise": {"thrust": 22.40, "tsfc": 79.56}}
    w2 = {}
    for k, fl in flights2.items():
        r = solve(e2, fl, "constant")
        w2[k] = {"thrust": r["thrust"], "tsfc": r["tsfc"]}
    rec["week2"] = {"model": w2, "reported": w2_rep}

    # Week 3: the revised case, and the checks on the recorded baseline
    e3 = Engine(m_ref=300, bpr=5.4, opr=32, fpr=1.7, tt4=1510, bleed=.06, m2=.415, kb=.96, nu=.34, cv=.985)
    r3 = solve(e3, Flight(), "constant")
    rec["week3_revised"] = {"model": {"thrust": r3["thrust"], "tsfc": r3["tsfc"], "A9": r3["A9"],
                                      "tt3": r3["tt3"], "D_fan": r3["D_fan"]},
                            "reported": {"thrust": 93.00, "tsfc": 37.08, "A9": 0.2462, "tt3": 834.7,
                                         "D_fan": 1.705}}
    e3b = Engine(m_ref=300, bpr=5.4, opr=32, fpr=1.7, tt4=1650, eta_fan=.90, eta_hpc=.88, eta_hpt=.90,
                 eta_lpt=.92, cv=1.0)
    rb = solve(e3b, Flight(), "constant")
    rec["week3_baseline_issue"] = {"tt3_recorded": 718.1, "tt3_isentropic": rb["tt3_isentropic"],
                                   "thrust_week2": 108.96, "thrust_from_stations": 111.86}

    # Stepwise change log from the Week 3 revised case to the Week 4 design (TSFC and specific thrust)
    steps = []
    cur = e3
    gas = "constant"

    def log(label, eng, gas_):
        r = solve(eng, Flight(), gas_)
        steps.append({"step": label, "tsfc": r["tsfc"], "specific_thrust": r["specific_thrust"],
                      "thrust": r["thrust"], "tt4": eng.tt4, "m_ref": eng.m_ref})

    log("Week 3 revised case", cur, gas)
    gas = "variable"
    log("1. Real-gas cp(T) instead of constant cp", cur, gas)
    cur = replace(cur, bpr=5.7, opr=32.6)
    log("2. Published 5B4 BPR 5.7 and OPR 32.6", cur, gas)
    cur = replace(cur, tt4=1550.0)
    log("3. Tt4 = 1550 K (between the Week 2 and Week 3 values)", cur, gas)
    cur = replace(cur, m2=.55, kb=.96, nu=.32)
    log("4. Fan-face sizing at typical M2 = 0.55, nu = 0.32", cur, gas)
    cur = calibrate(cur)
    log("5. Airflow calibrated to the 120.1 kN rating", cur, gas)
    res["reconciliation"] = rec
    res["change_log"] = steps


# ----------------------------------------------------------------------------------------------
def sensitivities(res):
    """One-at-a-time changes around the design, at takeoff and cruise (variable-property model)."""
    cases = [
        ("Tt4 +/- 50 K", "tt4", 50.0, "abs"),
        ("Turbine efficiencies (HPT and LPT) +/- 0.02", ("eta_hpt", "eta_lpt"), 0.02, "abs"),
        ("Fan efficiency +/- 0.02", "eta_fan", 0.02, "abs"),
        ("HPC efficiency +/- 0.02", "eta_hpc", 0.02, "abs"),
        ("Nozzle velocity coefficient +/- 0.01", "cv", 0.01, "abs"),
        ("Combustor pressure ratio +/- 0.01", "pi_burner", 0.01, "abs"),
        ("Duct pressure ratio +/- 0.01", "pi_duct", 0.01, "abs"),
        ("Inlet recovery +/- 0.01", "pi_inlet", 0.01, "abs"),
        ("Cooling bleed 0.03 / 0.10 (design 0.06)", "bleed", None, "bleed"),
        ("Fan pressure ratio +/- 0.10", "fpr", 0.10, "abs"),
        ("Overall pressure ratio +/- 2", "opr", 2.0, "abs"),
        ("Bypass ratio +/- 0.3", "bpr", 0.3, "abs"),
        ("Combustion efficiency +/- 0.005", "eta_b", 0.005, "abs"),
    ]
    out = []
    base = {n: solve(DESIGN, fl, GAS) for n, fl in POINTS.items() if n != "Climb (5 km, M 0.50)"}

    def run(eng):
        rr = {}
        for n, fl in POINTS.items():
            if n == "Climb (5 km, M 0.50)":
                continue
            r = solve(eng, fl, GAS)
            rr[n] = (r["tsfc"], r["thrust"])
        return rr

    b = {n: (r["tsfc"], r["thrust"]) for n, r in base.items()}
    for label, fld, d, kind in cases:
        if kind == "bleed":
            lo_e, hi_e = replace(DESIGN, bleed=0.03), replace(DESIGN, bleed=0.10)
        else:
            flds = fld if isinstance(fld, tuple) else (fld,)
            lo_e = replace(DESIGN, **{f: getattr(DESIGN, f) - d for f in flds})
            hi_e = replace(DESIGN, **{f: getattr(DESIGN, f) + d for f in flds})
        try:
            lo, hi = run(lo_e), run(hi_e)
        except ValueError as exc:
            out.append({"case": label, "error": str(exc)}); continue
        row = {"case": label}
        for n in b:
            tag = "to" if n.startswith("Takeoff") else "cr"
            row[f"tsfc_{tag}_lo"] = percent_error(lo[n][0], b[n][0])
            row[f"tsfc_{tag}_hi"] = percent_error(hi[n][0], b[n][0])
            row[f"f_{tag}_lo"] = percent_error(lo[n][1], b[n][1])
            row[f"f_{tag}_hi"] = percent_error(hi[n][1], b[n][1])
        out.append(row)
    res["sensitivity"] = out


# ----------------------------------------------------------------------------------------------
MC_DIST = {   # name: (kind, a, b) normal(mean, sd) or uniform(lo, hi)
    "tt4": ("n", 1550.0, 50.0), "eta_fan": ("n", .92, .01), "eta_hpc": ("n", .90, .01),
    "eta_hpt": ("n", .91, .01), "eta_lpt": ("n", .93, .01), "eta_b": ("n", .995, .002),
    "pi_burner": ("n", .95, .005), "pi_duct": ("n", .98, .005), "pi_inlet": ("n", .99, .003),
    "cv": ("n", .985, .004), "bleed": ("u", .03, .10), "fpr": ("n", 1.70, .04),
    "opr": ("n", 32.6, .5), "bpr": ("n", 5.7, .10),
}
MC_LABEL = {"tt4": "Turbine entry temperature", "eta_fan": "Fan efficiency", "eta_hpc": "HPC efficiency",
            "eta_hpt": "HPT efficiency", "eta_lpt": "LPT efficiency", "eta_b": "Combustion efficiency",
            "pi_burner": "Combustor pressure ratio", "pi_duct": "Duct pressure ratio",
            "pi_inlet": "Inlet recovery", "cv": "Nozzle velocity coefficient", "bleed": "Cooling bleed",
            "fpr": "Fan pressure ratio", "opr": "Overall pressure ratio", "bpr": "Bypass ratio"}


def monte_carlo(res, n=3000, seed=20261215):
    rng = random.Random(seed)
    names = list(MC_DIST)
    X, Y, fails = [], [], 0
    for _ in range(n):
        draw = {}
        for k, (kind, a, b) in MC_DIST.items():
            v = rng.gauss(a, b) if kind == "n" else rng.uniform(a, b)
            if k in ("eta_fan", "eta_hpc", "eta_hpt", "eta_lpt", "eta_b", "pi_burner", "pi_duct",
                     "pi_inlet", "cv"):
                while v > 1.0:                      # efficiencies and recoveries cannot exceed 1
                    v = rng.gauss(a, b)
            draw[k] = v
        try:
            eng = replace(DESIGN, **draw)
            to = solve(eng, POINTS["Takeoff (SLS)"], GAS)
            cr = solve(eng, POINTS["Cruise (35 kft, M 0.80)"], GAS)
        except ValueError:
            fails += 1
            continue
        X.append([draw[k] for k in names])
        Y.append([to["tsfc"], to["thrust"], to["specific_thrust"], cr["tsfc"], cr["thrust"]])
    import numpy as np
    X, Y = np.array(X), np.array(Y)
    outs = ["tsfc_to", "thrust_to", "fs_to", "tsfc_cr", "thrust_cr"]
    summary, shares = {}, {}
    for j, o in enumerate(outs):
        y = Y[:, j]
        summary[o] = {"mean": float(y.mean()), "sd": float(y.std(ddof=1)),
                      "p2_5": float(np.percentile(y, 2.5)), "p97_5": float(np.percentile(y, 97.5)),
                      "cv_pct": float(y.std(ddof=1) / y.mean() * 100)}
        Z = (X - X.mean(0)) / X.std(0)
        yz = (y - y.mean()) / y.std()
        src, *_ = np.linalg.lstsq(Z, yz, rcond=None)
        r2 = float(1 - np.sum((yz - Z @ src) ** 2) / np.sum(yz ** 2))
        share = src ** 2 / np.sum(src ** 2) * r2
        shares[o] = {"r2": r2, "src": {k: float(s) for k, s in zip(names, src)},
                     "share": {k: float(s) for k, s in zip(names, share)}}
    pub = {"tsfc_to_in_band": float(np.mean((Y[:, 0] >= PUBLISHED["tsfc_to_lo"]) & (Y[:, 0] <= PUBLISHED["tsfc_to_hi"]))),
           "tsfc_cr_within_10pct": float(np.mean(abs(Y[:, 3] / PUBLISHED["tsfc_cr"] - 1) <= .10))}
    res["monte_carlo"] = {"n_requested": n, "n_ok": int(len(Y)), "n_failed": fails, "seed": seed,
                          "distributions": {k: list(v) for k, v in MC_DIST.items()},
                          "labels": MC_LABEL, "summary": summary, "shares": shares, "published_hit": pub,
                          "samples": {"tsfc_to": Y[:, 0].tolist(), "tsfc_cr": Y[:, 3].tolist(),
                                      "thrust_to": Y[:, 1].tolist()}}


# ----------------------------------------------------------------------------------------------
def parametric(res):
    p = {}
    # OPR x Tt4 at takeoff, and at cruise with explicit Tt4
    p["opr_tt4_to"], p["opr_tt4_cr"] = [], []
    for tt4 in (1450.0, 1550.0, 1650.0):
        for opr in range(20, 52, 2):
            eng = replace(DESIGN, opr=float(opr), tt4=tt4)
            try:
                r = solve(eng, Flight(), GAS)
                p["opr_tt4_to"].append({"tt4": tt4, "opr": opr, "tsfc": r["tsfc"], "fs": r["specific_thrust"],
                                        "eta_th": r["eta_th"]})
            except ValueError:
                pass
    for tt4 in (1250.0, 1350.0, 1450.0):
        for opr in range(20, 52, 2):
            eng = replace(DESIGN, opr=float(opr))
            try:
                r = solve(eng, Flight(FT35K, 0.8, tt4=tt4), GAS)
                p["opr_tt4_cr"].append({"tt4": tt4, "opr": opr, "tsfc": r["tsfc"], "fs": r["specific_thrust"],
                                        "eta_th": r["eta_th"], "eta_p": r["eta_p"]})
            except ValueError:
                pass
    p["bpr_cr"] = []
    for bpr in [4, 5, 5.7, 6.5, 7.5, 8.5, 10]:
        try:
            r = solve(replace(DESIGN, bpr=float(bpr)), Flight(FT35K, 0.8, tt4=1329.0), GAS)
            p["bpr_cr"].append({"bpr": bpr, "tsfc": r["tsfc"], "fs": r["specific_thrust"], "eta_th": r["eta_th"],
                                "eta_p": r["eta_p"], "eta_o": r["eta_o"]})
        except ValueError:
            pass
    p["mach_cr"] = []
    for mach in [0.0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.85]:
        r = solve(DESIGN, Flight(FT35K, mach), GAS)
        p["mach_cr"].append({"mach": mach, "thrust": r["thrust"], "tsfc": r["tsfc"], "eta_th": r["eta_th"],
                             "eta_p": r["eta_p"], "eta_o": r["eta_o"]})
    # bypass-ratio trade at constant takeoff thrust: airflow is re-calibrated for each BPR
    p["bpr_size"] = []
    for bpr in (4.5, 5.7, 7.0, 8.0):
        try:
            eng = calibrate(replace(DESIGN, bpr=float(bpr)))
            to = solve(eng, Flight(), GAS)
            cr = solve(eng, Flight(FT35K, 0.8), GAS)
            p["bpr_size"].append({"bpr": bpr, "m": eng.m_ref, "d_fan": to["D_fan"], "tsfc_to": to["tsfc"],
                                  "tsfc_cr": cr["tsfc"], "thrust_cr": cr["thrust"], "npr_core": to["npr_core"],
                                  "tip_mach": to["tip_mach"](1.0)})
        except ValueError as exc:
            p["bpr_size"].append({"bpr": bpr, "error": str(exc)})
    res["parametric"] = p


# ----------------------------------------------------------------------------------------------
def failure(res):
    to = solve(DESIGN, POINTS["Takeoff (SLS)"], GAS)
    fm = failure_modes(to)
    fm15 = failure_modes(to, tip_limit=1.35)
    fm["n1_max_pct_at_1p35"] = fm15["n1_max_pct"]
    res["failure_modes"] = fm
    res["tip_mach_curve"] = [{"n1_pct": p, "mach": to["tip_mach"](p / 100)} for p in range(60, 106, 2)]
    # cooling effectiveness required vs Tt4 and allowable metal temperature
    cool = []
    for tt4 in range(1400, 1701, 25):
        try:
            r = solve(replace(DESIGN, tt4=float(tt4)), Flight(), GAS)
        except ValueError:
            continue
        row = {"tt4": tt4, "tt3": r["tt3"]}
        for tm in (1100, 1150, 1200):
            row[f"phi_{tm}"] = (tt4 - tm) / (tt4 - r["tt3"])
        cool.append(row)
    res["cooling_curve"] = cool
    # blade metal temperature if cooling effectiveness is lost
    tg, tc = to["tt4_used"], to["tt3"]
    res["cooling_loss"] = [{"phi": ph, "t_metal": tg - ph * (tg - tc)} for ph in (0.70, 0.60, 0.50, 0.40, 0.20, 0.0)]
    # core power margin: lowest Tt4 at which the core nozzle still has a pressure ratio above ambient
    lo, hi = 1300.0, DESIGN.tt4
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        try:
            solve(replace(DESIGN, tt4=mid), Flight(), GAS)
            hi = mid
        except ValueError:
            lo = mid
    res["tt4_min_core"] = hi
    # takeoff and cruise combustor, choking and stress margins
    cr = solve(DESIGN, POINTS["Cruise (35 kft, M 0.80)"], GAS)
    res["margins"] = {"blade_limit_MPa": 450.0, "hoop_limit_MPa": 520.0,
                      "blade_margin": 450.0 / fm["blade_stress_MPa"],
                      "hoop_margin": 520.0 / fm["hoop_stress_MPa"],
                      "cruise_equivalence_ratio": cr["phi_equivalence"],
                      "cruise_npr_core": cr["npr_core"], "cruise_core_choked": cr["core_choked"]}


def main():
    res = {}
    design_and_benchmarks(res)
    gas_model_comparison(res)
    reconciliation(res)
    sensitivities(res)
    failure(res)
    parametric(res)
    monte_carlo(res)
    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    to = res["points"]["Takeoff (SLS)"]
    print(f"Calibrated airflow {DESIGN.m_ref:.1f} kg/s -> thrust {to['thrust']:.2f} kN, TSFC {to['tsfc']:.2f}")
    for b in res["benchmarks"]:
        print(f"  {b['quantity']:<36} model {b['model']:8.3f}  pub {b['pub_lo']:.3f}-{b['pub_hi']:.3f}  "
              f"err {b['error_pct_vs_mid']:+6.1f} %  {'PASS' if b['pass'] else 'FAIL'}")
    mc = res["monte_carlo"]
    print("MC", mc["n_ok"], "ok", mc["n_failed"], "failed")
    for k, v in mc["summary"].items():
        print("  ", k, {a: round(b, 3) for a, b in v.items()})


if __name__ == "__main__":
    main()
