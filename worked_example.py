"""Worked station-by-station calculation of the takeoff design point, with a hand check at every step.

Each step is computed from the cp(T) property model and then re-checked with a single mean cp
(mean cp = change in enthalpy / change in temperature), which is how a reader can verify it with a
calculator. Writes outputs/worked_example.json.   python worked_example.py
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cycle4 as c4
import validate as v

g = c4.Gas("variable")
e = v.DESIGN
r = c4.solve(e, c4.Flight(), "variable")
W = {}
m, mc, mb = r["m"], r["m_core"], r["m_byp"]
pt2 = r["ambient"]["Pt2"] * 1000; tt2 = r["ambient"]["Tt2"]
W["inlet"] = {"Tt2": tt2, "Pt2_kPa": pt2 / 1000, "m": m, "m_core": mc, "m_byp": mb, "m_bleed": r["m_bleed"]}

t13s = g.isentropic_T(tt2, e.fpr)
cp_f = (g.h(r["tt13"]) - g.h(tt2)) / (r["tt13"] - tt2)
W["fan"] = {"pr": e.fpr, "Tt13s": t13s, "eta": e.eta_fan, "Tt13": r["tt13"], "mean_cp": cp_f,
            "check_dT": (t13s - tt2) / e.eta_fan, "W_MW": r["w_fan"], "check_W_MW": m * cp_f * (r["tt13"] - tt2) / 1e6,
            "Pt13_kPa": e.fpr * pt2 / 1000}
pr_hpc = e.opr / e.fpr
t3s = g.isentropic_T(r["tt13"], pr_hpc)
cp_c = (g.h(r["tt3"]) - g.h(r["tt13"])) / (r["tt3"] - r["tt13"])
W["hpc"] = {"pr": pr_hpc, "Tt3s": t3s, "eta": e.eta_hpc, "Tt3": r["tt3"], "mean_cp": cp_c,
            "check_dT": (t3s - r["tt13"]) / e.eta_hpc, "W_MW": r["w_hpc"],
            "check_W_MW": mc * cp_c * (r["tt3"] - r["tt13"]) / 1e6, "Pt3_kPa": r["pt3"]}
fb = r["f_burner"]
h_air3 = g.h(r["tt3"]); h_gas4 = g.h(r["tt4_used"], fb)
cp_g_mean = (g.h(r["tt4_used"], fb) - g.h(r["tt3"], fb)) / (r["tt4_used"] - r["tt3"])
W["burner"] = {"Tt4": r["tt4_used"], "h_air_Tt3_kJ": h_air3 / 1e3, "h_gas_Tt4_kJ": h_gas4 / 1e3, "eta_b": e.eta_b, "LHV_MJ": c4.LHV / 1e6,
               "f": fb, "m_burn": mc - r["m_bleed"], "m_fuel": r["m_fuel"], "Pt4_kPa": r["pt4"],
               "f_hand": ((1 + fb) * h_gas4 - h_air3) / (e.eta_b * c4.LHV),
               "phi": r["phi_equivalence"]}
m_hpt = W["burner"]["m_burn"] + r["m_fuel"]
h4 = g.h(r["tt4_used"], fb); w_hpt = r["w_hpt"] * 1e6
h45r = h4 - w_hpt / m_hpt
t45r = g.T_from_h(h45r, fb) if False else c4._bisect(lambda t: g.h(t, fb) - h45r, 300, 2500)
W["hpt"] = {"W_MW": r["w_hpt"], "m_hpt": m_hpt, "Tt45_rotor": t45r, "dT": r["tt4_used"] - t45r, "Pt45_kPa": r["pt45"],
            "mean_cp": (h4 - h45r) / (r["tt4_used"] - t45r), "check_dT": w_hpt / (m_hpt * (h4 - h45r) / (r["tt4_used"] - t45r))}
W["mix"] = {"m_bleed": r["m_bleed"], "Tt3_bleed": r["tt3"], "Tt45": r["tt45"], "m_gas": r["m_gas"]}
cp_l = (g.h(r["tt45"], r["f_mix"]) - g.h(r["tt5"], r["f_mix"])) / (r["tt45"] - r["tt5"])
W["lpt"] = {"W_MW": r["w_lpt"], "dT": r["tt45"] - r["tt5"], "check_dT": r["w_lpt"] * 1e6 / (r["m_gas"] * cp_l), "mean_cp": cp_l,
            "Tt5": r["tt5"], "Pt5_kPa": r["pt5"]}
W["nozzles"] = {"core_NPR": r["npr_core"], "core_choked": r["core_choked"], "byp_NPR": r["npr_byp"], "byp_choked": r["byp_choked"],
                "M9": r["stations"]["9"]["M"], "V9": r["stations"]["9"]["V"], "A9": r["A9"],
                "M8": r["stations"]["8"]["M"], "V8": r["stations"]["8"]["V"], "A8": r["A8"],
                "F_core": r["thrust_core"], "F_byp": r["thrust_byp"], "cv": e.cv}
W["result"] = {"F_net": r["thrust"], "m_fuel": r["m_fuel"], "tsfc": r["tsfc"], "eta_th": r["eta_th"], "Fs": r["specific_thrust"]}
json.dump(W, open(os.path.join(v.OUT, "worked_example.json"), "w"), indent=1)
for k, d in W.items():
    print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in d.items()})
