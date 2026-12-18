"""Week 4 propulsion prototype: interactive front end for cycle4.py (CFM56-5B4-class turbofan).

Run:  streamlit run app.py
All physics lives in cycle4.py; this file only collects inputs and draws results.
Validation and Monte Carlo tabs read outputs/results.json, produced by validate.py.
"""
import json
import os
from dataclasses import replace

import plotly.graph_objects as go
import streamlit as st

import cycle4 as c4
from validate import BASE, calibrate, TO_THRUST_5B4, FT35K

HERE = os.path.dirname(os.path.abspath(__file__))
NAVY, ORANGE, TEAL = "#1F3A5F", "#D9622B", "#2A8C82"

st.set_page_config(page_title="Turbofan cycle model", layout="wide")
st.title("CFM56-5B4-class turbofan: cycle, validation and uncertainty")
st.caption("One-dimensional steady design-point model. Only airflow is calibrated (to 120.1 kN takeoff thrust).")


@st.cache_data
def load_results():
    p = os.path.join(HERE, "outputs", "results.json")
    if not os.path.exists(p):
        return None
    with open(p) as fh:
        return json.load(fh)


R = load_results()

# ---------------------------------------------------------------- sidebar inputs
sb = st.sidebar
sb.header("Engine inputs")
gas = sb.radio("Gas model", ["variable", "constant"], help="variable = cp(T) fitted to Cantera; constant = Weeks 2-3 model")
bpr = sb.slider("Bypass ratio", 3.0, 8.0, 5.7, 0.1)
opr = sb.slider("Overall pressure ratio", 20.0, 50.0, 32.6, 0.2)
fpr = sb.slider("Fan pressure ratio", 1.4, 2.0, 1.70, 0.01)
tt4 = sb.slider("Takeoff turbine entry temperature Tt4 (K)", 1300, 1750, 1550, 10)
bleed = sb.slider("Cooling bleed (fraction of core flow)", 0.0, 0.12, 0.06, 0.005)
eta_t = sb.slider("Turbine efficiency (HPT and LPT, offset from 0.91/0.93)", -0.03, 0.03, 0.0, 0.005)
cv = sb.slider("Nozzle velocity coefficient", 0.95, 1.0, 0.985, 0.005)
m2 = sb.slider("Fan-face Mach number (sizing only)", 0.45, 0.65, 0.55, 0.01)
fixed_thrust = sb.checkbox("Re-calibrate airflow to 120.1 kN", True)
sb.caption("Unchecked: airflow stays at 370.2 kg/s and thrust changes with the inputs.")

eng = replace(BASE, bpr=bpr, opr=opr, fpr=fpr, tt4=float(tt4), bleed=bleed, eta_hpt=0.91 + eta_t,
              eta_lpt=0.93 + eta_t, cv=cv, m2=m2)
try:
    if fixed_thrust:
        eng = calibrate(eng, gas)
    else:
        eng = replace(eng, m_ref=370.2445)
    to = c4.solve(eng, c4.Flight(), gas)
except Exception as e:  # infeasible designs are reported, not hidden
    st.error(f"This design is not feasible in the model: {e}")
    st.stop()

PTS = {"Takeoff (SLS)": c4.Flight(0, 0.0), "Climb (5 km, M 0.50)": c4.Flight(5000, 0.5), "Cruise (35 kft, M 0.80)": c4.Flight(FT35K, 0.8)}
RES = {}
for k, fl in PTS.items():
    try:
        RES[k] = c4.solve(eng, fl, gas)
    except Exception as e:
        RES[k] = {"error": str(e)}

t1, t2, t3, t4, t5, t6 = st.tabs(["Design point", "Operating points", "Validation", "Uncertainty", "Failure modes", "Trade study"])

# ---------------------------------------------------------------- tab 1
with t1:
    c = st.columns(5)
    c[0].metric("Thrust (kN)", f"{to['thrust']:.1f}")
    c[1].metric("TSFC (kg/(kN h))", f"{to['tsfc']:.2f}")
    c[2].metric("Airflow (kg/s)", f"{to['m']:.0f}")
    c[3].metric("Fan diameter (m)", f"{to['D_fan']:.3f}")
    c[4].metric("Tt3 (K)", f"{to['tt3']:.0f}")
    order = ["2", "13", "25", "3", "4", "45", "5", "9", "8"]
    rows = [{"Station": k, "M": s["M"], "Tt (K)": s["Tt"], "Pt (kPa)": s["Pt"], "Ts (K)": s["Ts"], "Ps (kPa)": s["Ps"],
             "V (m/s)": s["V"], "mdot (kg/s)": s["mdot"], "A (m2)": s["A"]} for k, s in ((k, to["stations"][k]) for k in order)]
    st.dataframe(rows, hide_index=True, width="stretch")
    fig = go.Figure()
    xs = ["2", "25", "3", "4", "45", "5"]
    fig.add_scatter(x=xs, y=[to["stations"][k]["Tt"] for k in xs], mode="lines+markers", name="Tt (K)", line=dict(color=ORANGE))
    fig.add_scatter(x=xs, y=[to["stations"][k]["Pt"] for k in xs], mode="lines+markers", name="Pt (kPa)", yaxis="y2", line=dict(color=NAVY))
    fig.update_layout(title="Core stream through the engine (takeoff)", yaxis=dict(title="Tt (K)"),
                      yaxis2=dict(title="Pt (kPa)", overlaying="y", side="right", type="log"), height=380, margin=dict(t=50))
    st.plotly_chart(fig, width="stretch")
    st.caption("Notes: core nozzle %s at takeoff (pressure ratio %.2f); fuel flow %.3f kg/s; fuel-air ratio %.4f."
               % ("choked" if to["core_choked"] else "unchoked", to["npr_core"], to["m_fuel"], to["f_burner"]))

# ---------------------------------------------------------------- tab 2
with t2:
    keys = [("m", "Airflow (kg/s)", 1), ("tt4_used", "Tt4 (K)", 0), ("thrust", "Net thrust (kN)", 1), ("ram_drag", "Ram drag (kN)", 1),
            ("tsfc", "TSFC (kg/(kN h))", 2), ("specific_thrust", "Specific thrust (N s/kg)", 0), ("eta_th", "Thermal efficiency", 3),
            ("eta_p", "Propulsive efficiency", 3), ("eta_o", "Overall efficiency", 3), ("npr_core", "Core nozzle pressure ratio", 2), ("A9", "Core nozzle area (m2)", 4)]
    table = []
    for key, label, d in keys:
        row = {"Quantity": label}
        for name, r in RES.items():
            row[name] = round(r[key], d) if key in r else "infeasible"
        table.append(row)
    st.dataframe(table, hide_index=True, width="stretch")
    st.info("Climb and cruise hold Tt4/Tt2 at the takeoff value and scale airflow by corrected flow (no component maps).")

# ---------------------------------------------------------------- tab 3
with t3:
    if R is None:
        st.warning("Run `python validate.py` first to create outputs/results.json.")
    else:
        st.subheader("Predictions against published CFM56-5B data (design inputs, not the sliders)")
        st.dataframe([{"Quantity": b["quantity"], "Model": round(b["model"], 3), "Error vs published mid-point (%)": round(b["error_pct_vs_mid"], 2),
                       "Tolerance (%)": b["tolerance_pct"], "Pass": b["pass"]} for b in R["benchmarks"]], hide_index=True, width="stretch")
        g = R["gas_model"]
        st.subheader("Gas model against Cantera")
        st.dataframe([{"Point": p, "Model": m, "Net thrust (kN)": round(v[m]["thrust"], 2), "TSFC": round(v[m]["tsfc"], 2)}
                      for p, v in g.items() for m in ("constant", "variable", "cantera")], hide_index=True, width="stretch")
        st.subheader("Reproduction of Weeks 1-3")
        rec = R["reconciliation"]
        st.write("Week 3 revised case: thrust %.2f kN, TSFC %.2f, A9 %.4f m2 (reported 93.00, 37.08, 0.2462)."
                 % (rec["week3_revised"]["model"]["thrust"], rec["week3_revised"]["model"]["tsfc"], rec["week3_revised"]["model"]["A9"]))

# ---------------------------------------------------------------- tab 4
with t4:
    if R is None:
        st.warning("Run `python validate.py` first.")
    else:
        mc = R["monte_carlo"]
        st.write(f"{mc['n_ok']} valid draws of 14 inputs ({mc['n_failed']} infeasible), seed {mc['seed']}.")
        st.dataframe([{"Output": k, "Mean": round(v["mean"], 2), "Std": round(v["sd"], 2), "95% low": round(v["p2_5"], 2), "95% high": round(v["p97_5"], 2)}
                      for k, v in mc["summary"].items()], hide_index=True, width="stretch")
        out = st.selectbox("Variance shares for", list(mc["shares"].keys()))
        sh = sorted(mc["shares"][out]["share"].items(), key=lambda kv: kv[1])
        fig = go.Figure(go.Bar(x=[v * 100 for _, v in sh], y=[mc["labels"][k] for k, _ in sh], orientation="h", marker_color=NAVY))
        fig.update_layout(xaxis_title="Share of variance (%)", height=420, margin=dict(t=20))
        st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- tab 5
with t5:
    fm = c4.failure_modes(to)
    c = st.columns(4)
    c[0].metric("Fan tip Mach at 100% N1", f"{fm['tip_mach_100']:.2f}", f"limit {fm['tip_limit']:.2f} at N1 {fm['n1_max_pct']:.0f}%", delta_color="off")
    c[1].metric("HPT blade stress (MPa)", f"{fm['blade_stress_MPa']:.0f}", "allowable 450", delta_color="off")
    c[2].metric("Casing hoop stress (MPa)", f"{fm['hoop_stress_MPa']:.0f}", "allowable 520", delta_color="off")
    c[3].metric("Cooling effectiveness needed", f"{fm['cooling_eff_required']:.2f}", f"available {fm['cooling_eff_available']:.2f}", delta_color="off")
    if fm["tip_mach_100"] > fm["tip_limit"]:
        st.error("Fan tip relative Mach number exceeds the screening limit at 100% N1.")
    if fm["cooling_eff_required"] > fm["cooling_eff_available"]:
        st.error("Required HPT cooling effectiveness exceeds what is assumed available.")
    if not fm.get("core_choked", True) and to["npr_core"] < 1.2:
        st.warning("Core nozzle pressure ratio is low: little core power margin.")
    st.caption("Not modelled: compressor surge (no maps), combustor lean blowout, blade-off. Limits are screening values, not engine data.")

# ---------------------------------------------------------------- tab 6
with t6:
    st.subheader("TSFC against overall pressure ratio (current sliders)")
    pt = st.radio("Operating point", ["Takeoff (SLS)", "Cruise (35 kft, M 0.80)"], horizontal=True)
    fig = go.Figure()
    for t4v, col in ((1450, TEAL), (1550, NAVY), (1650, ORANGE)):
        xs, ys = [], []
        for o in range(20, 52, 4):
            try:
                e = replace(eng, opr=float(o), tt4=float(t4v))
                r = c4.solve(e, PTS[pt], gas)
                xs.append(o); ys.append(r["tsfc"])
            except Exception:
                pass
        fig.add_scatter(x=xs, y=ys, mode="lines+markers", name=f"Tt4 {t4v} K", line=dict(color=col))
    fig.update_layout(xaxis_title="OPR", yaxis_title="TSFC (kg/(kN h))", height=400, margin=dict(t=20))
    st.plotly_chart(fig, width="stretch")
    st.caption("Airflow is held at the current design value, so thrust varies; TSFC trend is the point of this chart.")
