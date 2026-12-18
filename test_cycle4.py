"""Tests for cycle4.py. Run: python -m pytest -q"""
import math
from dataclasses import replace

import pytest

import cycle4 as c4
from cycle4 import Engine, Flight, solve
from validate import BASE, DESIGN, calibrate, FT35K


def test_calibration_hits_rated_thrust():
    assert solve(DESIGN, Flight(), "variable")["thrust"] == pytest.approx(120.1, rel=1e-6)


def test_airflow_inside_published_range():
    assert 368.0 <= DESIGN.m_ref <= 439.0


def test_takeoff_tsfc_inside_published_band():
    t = solve(DESIGN, Flight(), "variable")["tsfc"]
    assert 0.3266 * 101.97 <= t <= 0.3536 * 101.97


def test_cruise_within_ten_percent_of_published():
    r = solve(DESIGN, Flight(FT35K, 0.8), "variable")
    assert abs(r["tsfc"] / (0.545 * 101.97) - 1) < 0.10


def test_week3_revised_case_reproduced():
    e = Engine(m_ref=300.0, bpr=5.4, opr=32.0, fpr=1.70, tt4=1510.0, eta_fan=0.92, eta_hpc=0.90, eta_hpt=0.91, eta_lpt=0.93,
               bleed=0.06, m2=0.415, kb=0.96, nu=0.32)
    r = solve(e, Flight(), "constant")
    assert r["thrust"] == pytest.approx(93.00, abs=0.05)
    assert r["tsfc"] == pytest.approx(37.08, abs=0.05)


def test_week1_turbojet_baseline_reproduced():
    """validate.py rebuilds the Week 1 turbojet (OPR 12, Tt4 1450 K) from its report formulas."""
    import io, contextlib
    res = {}
    __import__("validate").reconciliation(res)
    m = res["reconciliation"]["week1"]["model"]
    assert m["SLS"]["Fs"] == pytest.approx(862, rel=0.003)
    assert m["SLS"]["tsfc"] == pytest.approx(23.2, rel=0.005)
    assert m["SLS"]["eta_th"] == pytest.approx(0.423, rel=0.005)
    assert m["M0.85"]["Fs"] == pytest.approx(777, rel=0.003)
    assert m["M0.85"]["eta_p"] == pytest.approx(0.402, rel=0.005)


@pytest.mark.parametrize("pt", [Flight(), Flight(5000, 0.5), Flight(FT35K, 0.8)])
def test_energy_and_mass_balance(pt):
    r = solve(DESIGN, pt, "variable")
    assert r["m_core"] + r["m_byp"] == pytest.approx(r["m"], rel=1e-6)
    assert r["m_gas"] == pytest.approx(r["m_core"] + r["m_fuel"], rel=1e-6)
    assert r["thrust"] == pytest.approx(r["thrust_core"] + r["thrust_byp"] - r["ram_drag"], rel=1e-4)
    assert 0 < r["eta_th"] < 0.6 and 0 <= r["eta_p"] <= 1


def test_shaft_work_balance():
    r = solve(DESIGN, Flight(), "variable")
    assert r["w_hpt"] * DESIGN.eta_m == pytest.approx(r["w_hpc"], rel=0.02)
    assert r["w_lpt"] * DESIGN.eta_m == pytest.approx(r["w_fan"], rel=0.02)


def test_compressor_exit_not_below_isentropic():
    r = solve(DESIGN, Flight(), "variable")
    g = c4.Gas("variable")
    t13 = r["tt13"]
    assert r["tt3"] >= g.isentropic_T(t13, DESIGN.opr / DESIGN.fpr)


def test_constant_cp_overpredicts_tsfc_vs_variable():
    a = solve(DESIGN, Flight(), "constant")["tsfc"]
    b = solve(DESIGN, Flight(), "variable")["tsfc"]
    assert a > b * 1.04


def test_cruise_tt4_follows_similarity_rule():
    r = solve(DESIGN, Flight(FT35K, 0.8), "variable")
    assert r["tt4_used"] < DESIGN.tt4


def test_higher_tt4_raises_specific_thrust_and_tsfc():
    lo = solve(replace(DESIGN, tt4=1450.0), Flight(), "variable")
    hi = solve(replace(DESIGN, tt4=1650.0), Flight(), "variable")
    assert hi["specific_thrust"] > lo["specific_thrust"] and hi["tsfc"] > lo["tsfc"]


def test_higher_opr_lowers_tsfc_at_takeoff():
    lo = solve(replace(DESIGN, opr=24.0), Flight(), "variable")["tsfc"]
    hi = solve(replace(DESIGN, opr=40.0), Flight(), "variable")["tsfc"]
    assert hi < lo


def test_bpr8_is_infeasible_at_this_fan_pressure_ratio():
    with pytest.raises(Exception):
        solve(calibrate(replace(BASE, bpr=8.0)), Flight(), "variable")


def test_failure_mode_margins():
    fm = c4.failure_modes(solve(DESIGN, Flight(), "variable"))
    assert 1.3 < fm["tip_mach_100"] < 1.5
    assert fm["blade_stress_MPa"] < 450 and fm["hoop_stress_MPa"] < 520
    assert fm["cooling_eff_required"] < fm["cooling_eff_available"]


def test_isa_sea_level_and_tropopause():
    T, P = c4.isa(0.0)[:2]
    assert T == pytest.approx(288.15) and P == pytest.approx(101325.0, rel=1e-3)
    assert c4.isa(11000.0)[0] == pytest.approx(216.65, abs=0.01)


def test_input_validation_rejects_bad_efficiency():
    with pytest.raises(Exception):
        solve(replace(DESIGN, eta_hpc=1.2), Flight(), "variable")


def test_cantera_crosscheck_within_half_percent():
    ct = pytest.importorskip("cantera")
    import importlib.util, os
    p = os.path.join(os.path.dirname(__file__), "tools", "crosscheck_cantera.py")
    spec = importlib.util.spec_from_file_location("xc", p)
    xc = importlib.util.module_from_spec(spec); spec.loader.exec_module(xc)
    r_c = solve(DESIGN, Flight(), xc.CanteraGas())
    r_v = solve(DESIGN, Flight(), "variable")
    assert abs(r_v["tsfc"] / r_c["tsfc"] - 1) < 0.005
    assert abs(r_v["thrust"] / r_c["thrust"] - 1) < 0.005
