"""Draw every figure of the Week 4 dossier from outputs/results.json (run validate.py first).

    python make_figures.py
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon, Rectangle
from dataclasses import replace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cycle4 as c4
import validate as v

OUT = os.path.join(HERE, "outputs")
res = json.load(open(os.path.join(OUT, "results.json")))

NAVY, ORANGE, TEAL, GREY, RED, LIGHT = "#1F3A5F", "#D9622B", "#2A8C82", "#6B7280", "#B3261E", "#E8EDF3"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.labelsize": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#444",
    "axes.grid": True, "grid.color": "#D5DAE1", "grid.linewidth": 0.6, "legend.frameon": False,
    "figure.dpi": 100, "savefig.dpi": 220, "savefig.bbox": "tight", "axes.axisbelow": True,
})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- 1 workflow ---------------------
def fig_workflow():
    fig, ax = plt.subplots(figsize=(9.2, 4.3))
    ax.set_xlim(0, 100); ax.set_ylim(0, 50); ax.axis("off")

    def box(x, y, w, h, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc="white", ec=color, lw=1.6))
        ax.add_patch(Rectangle((x - 0.4, y + h - 5.2), w + 0.8, 5.6, fc=color, ec=color))
        ax.text(x + w / 2, y + h - 2.4, title, ha="center", va="center", color="white", fontsize=8.6,
                fontweight="bold")
        ax.text(x + w / 2, y + (h - 5.2) / 2, body, ha="center", va="center", fontsize=7.4, color="#222",
                linespacing=1.3)

    def arrow(x1, y1, x2, y2, color=GREY, style="-|>"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=11, color=color, lw=1.4))

    box(1, 27, 20, 20, "1  INPUTS", "Published: BPR 5.7,\nOPR 32.6, N1, N2,\nthrust 120.1 kN\nTypical practice:\nefficiencies, losses,\nTt4 1550 K, bleed 6 %", NAVY)
    box(26, 27, 22, 20, "2  CYCLE MODEL", "Station march 0 to 9\nfan, HPC, burner,\nHPT, LPT, 2 nozzles\nreal-gas cp(T)\nSizing by continuity", NAVY)
    box(53, 27, 20, 20, "3  CALIBRATE", "One parameter:\nairflow scaled so that\ntakeoff thrust =\n120.1 kN\n(m = 370 kg/s)", ORANGE)
    box(78, 27, 21, 20, "4  PREDICT", "Takeoff TSFC, fan\ndiameter, airflow,\ncruise TSFC and thrust,\nstresses, margins", TEAL)
    box(1, 2, 28, 18, "5  VALIDATE", "Predictions vs published\nCFM56-5B data not used\nin calibration\nReal-gas check vs Cantera", TEAL)
    box(34, 2, 31, 18, "6  UNCERTAINTY", "One-at-a-time sensitivities\nMonte Carlo, 14 inputs, 3,000 runs\nGas-model and model-form error\nError budget by input", ORANGE)
    box(70, 2, 29, 18, "7  DECIDE", "Conclusions with error bars\nFailure-mode margins\nRecommendations\nModel revisions logged", NAVY)
    arrow(21.6, 37, 25.4, 37); arrow(48.6, 37, 52.4, 37); arrow(73.6, 37, 77.4, 37)
    ax.plot([88.5, 88.5, 15], [26.2, 23.4, 23.4], color=GREY, lw=1.4)
    arrow(15, 23.4, 15, 20.7)
    arrow(29.6, 11, 33.4, 11); arrow(65.6, 11, 69.4, 11)
    arrow(26, 20.7, 31, 26.4, ORANGE)
    ax.text(32.5, 23.9, "disagreement: revise the model", fontsize=7.2, color=ORANGE, style="italic")
    save(fig, "fig1_workflow.png")


# ---------------------------------------------------------------- 2 layout -----------------------
def fig_layout():
    fig, ax = plt.subplots(figsize=(9.2, 3.5))
    ax.set_xlim(0, 100); ax.set_ylim(-31, 30); ax.axis("off"); ax.set_aspect("auto")
    # engine body (core) and cowl
    ax.add_patch(Polygon([[8, 14], [62, 14], [74, 8], [74, -8], [62, -14], [8, -14]], fc="#EEF2F7", ec=NAVY, lw=1.4))
    ax.add_patch(Polygon([[12, 18], [66, 15], [66, -15], [12, -18]], fc="none", ec=GREY, lw=1.0, ls="--"))
    def blk(x0, x1, h0, h1, color, label, ly=0):
        ax.add_patch(Polygon([[x0, h0], [x1, h1], [x1, -h1], [x0, -h0]], fc=color, ec="#222", lw=0.8, alpha=0.9))
        ax.text((x0 + x1) / 2, ly, label, ha="center", va="center", fontsize=8, color="white", fontweight="bold")
    blk(10, 20, 17, 15, ORANGE, "FAN")
    blk(22, 36, 9, 6, NAVY, "HPC")
    ax.add_patch(Rectangle((36, -6), 8, 12, fc="#F2B279", ec="#222", lw=0.8, zorder=3))
    ax.text(40, 0, "BURN", ha="center", va="center", fontsize=8, fontweight="bold", zorder=6)
    blk(44, 50, 6, 8, TEAL, "HPT")
    blk(52, 62, 8, 12, TEAL, "LPT")
    ax.plot([20, 62], [0, 0], color="#222", lw=1.0, ls="-.", zorder=1)
    ax.text(41, -3.5, "", fontsize=7)
    # stations
    for x, lab in [(5, "0"), (10, "2"), (22, "13"), (36, "3"), (44, "4"), (51, "45"), (62, "5"), (74, "9"), (66, "8")]:
        y = 24 if lab not in ("8",) else -23
        ax.plot([x, x], [y - 4 if y > 0 else y + 3, 15 if y > 0 else -15], color=GREY, lw=0.7, ls=":", zorder=0)
        ax.text(x, y, lab, ha="center", va="center", fontsize=8, color=NAVY, fontweight="bold",
                bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec=NAVY, lw=0.9))
    ax.annotate("", xy=(8, 0), xytext=(0, 0), arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.6))
    ax.text(1, 3, "V$_0$", color=NAVY, fontsize=9)
    ax.annotate("", xy=(98, 0), xytext=(75, 0), arrowprops=dict(arrowstyle="-|>", color=RED, lw=2.2))
    ax.annotate("", xy=(92, 17), xytext=(66, 17), arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=2.2))
    ax.annotate("", xy=(92, -19), xytext=(66, -19), arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=2.2))
    ax.text(93, 4, "core jet", fontsize=8, color=RED); ax.text(81, 20.5, "bypass jet", fontsize=8, color=ORANGE)
    ax.text(50, -22.5, "", fontsize=7)
    ax.text(2, -29, "LP shaft: fan driven by LPT.   HP shaft: HPC driven by HPT.   6 % of core flow bled from the HPC exit "
            "to cool the HPT and re-enters after the HPT rotor.", fontsize=7.5, color="#333")
    save(fig, "fig2_layout.png")


# ---------------------------------------------------------------- 3 station profile ---------------
def fig_stations():
    order = ["2", "13", "3", "4", "45", "5", "9"]
    labels = ["2\nfan face", "13\nfan exit", "3\nHPC exit", "4\nHPT inlet", "45\nHPT exit", "5\nLPT exit", "9\nnozzle"]
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.5))
    for name, col, mk in (("Takeoff (SLS)", NAVY, "o"), ("Cruise (35 kft, M 0.80)", ORANGE, "s")):
        st = res["points"][name]["stations"]
        axs[0].plot(range(len(order)), [st[k]["Tt"] for k in order], marker=mk, color=col, lw=1.8, label=name)
        axs[1].plot(range(len(order)), [st[k]["Pt"] for k in order], marker=mk, color=col, lw=1.8, label=name)
    for a, yl, tt in zip(axs, ("Total temperature (K)", "Total pressure (kPa, log scale)"), ("Core stream temperature", "Core stream pressure")):
        a.set_xticks(range(len(order))); a.set_xticklabels(labels, fontsize=7.5); a.set_ylabel(yl); a.set_title(tt)
    axs[1].set_yscale("log"); axs[0].legend(loc="upper left", fontsize=8)
    st = res["points"]["Takeoff (SLS)"]["stations"]
    axs[0].annotate(f"{st['4']['Tt']:.0f} K", (3, st["4"]["Tt"]), textcoords="offset points", xytext=(6, 4), fontsize=8, color=NAVY)
    axs[1].annotate(f"{st['3']['Pt']/1000:.2f} MPa", (2, st["3"]["Pt"]), textcoords="offset points", xytext=(5, 5), fontsize=8, color=NAVY)
    fig.tight_layout()
    save(fig, "fig3_stations.png")


# ---------------------------------------------------------------- 4 validation ------------------
def fig_validation():
    rows = res["benchmarks"]
    fig, ax = plt.subplots(figsize=(9.2, 3.4))
    for i, b in enumerate(rows):
        mid = 0.5 * (b["pub_lo"] + b["pub_hi"])
        lo, hi = (b["pub_lo"] / mid - 1) * 100, (b["pub_hi"] / mid - 1) * 100
        tol = b["tolerance_pct"]
        y = len(rows) - 1 - i
        ax.add_patch(Rectangle((-tol, y - 0.32), 2 * tol, 0.64, fc=LIGHT, ec="none"))
        if hi - lo > 0.5:
            ax.add_patch(Rectangle((lo, y - 0.16), hi - lo, 0.32, fc=TEAL, ec="none", alpha=0.85))
        ax.plot([0, 0], [y - 0.32, y + 0.32], color=GREY, lw=0.8)
        ax.plot(b["error_pct_vs_mid"], y, marker="D", ms=8, color=ORANGE if b["pass"] else RED, mec="white", zorder=5)
        ax.text(max(tol, abs(b["error_pct_vs_mid"])) + 1.2, y, f"{b['error_pct_vs_mid']:+.1f} %", va="center", fontsize=8.5,
                fontweight="bold", color=NAVY)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["quantity"] for r in rows][::-1], fontsize=8.5)
    ax.set_xlim(-14, 20); ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlabel("Model minus published, % of published value   (diamond = model, teal = published range, grey = tolerance band)")
    ax.set_title("Model predictions against published CFM56-5B data")
    ax.grid(axis="y", visible=False)
    save(fig, "fig4_validation.png")


# ---------------------------------------------------------------- 5 gas model --------------------
def fig_gas():
    g = res["gas_model"]
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.2))
    for ax, key, ttl in ((axs[0], "tsfc", "TSFC"), (axs[1], "thrust", "Net thrust at fixed engine size")):
        xs, w = [0, 1], 0.32
        for j, (mdl, col, lab) in enumerate((("constant", GREY, "Constant cp (Weeks 2 and 3)"),
                                              ("variable", NAVY, "cp(T) fit (Week 4)"))):
            vals = [(g[n][mdl][key] / g[n]["cantera"][key] - 1) * 100 for n in ("Takeoff (SLS)", "Cruise (35 kft, M 0.80)")]
            bars = ax.bar([x + (j - 0.5) * w for x in xs], vals, w, color=col, label=lab)
            for b_, val in zip(bars, vals):
                fmt = f"{val:+.1f} %" if abs(val) > 0.5 else f"{val:+.2f} %"
                ax.text(b_.get_x() + b_.get_width() / 2, val + (0.02 * (1 if val >= 0 else -1)) * 1.0 + (0.35 if val >= 0 else -0.35) * (1 if abs(val) > 0.5 else 0.25),
                        fmt, ha="center", va="bottom" if val >= 0 else "top", fontsize=8, fontweight="bold")
        ax.axhline(0, color="#222", lw=1.0)
        ax.set_xticks(xs); ax.set_xticklabels(["Takeoff", "Cruise"]); ax.set_ylabel("Difference from Cantera real-gas result (%)")
        ax.set_title(ttl); ax.margins(y=0.2)
    axs[0].legend(fontsize=7.5, loc="upper left")
    fig.tight_layout()
    save(fig, "fig5_gasmodel.png")


# ---------------------------------------------------------------- 6 tornado ----------------------
def fig_tornado():
    rows = [r for r in res["sensitivity"] if "error" not in r]
    key = lambda r: max(abs(r["tsfc_to_lo"]), abs(r["tsfc_to_hi"]), abs(r["tsfc_cr_lo"]), abs(r["tsfc_cr_hi"]))
    order = sorted(rows, key=key)
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 4.2), sharey=True)
    for ax, tag, ttl in ((axs[0], "to", "Takeoff TSFC"), (axs[1], "cr", "Cruise TSFC")):
        for i, r in enumerate(order):
            ax.barh(i, r[f"tsfc_{tag}_lo"], color=ORANGE, height=0.62)
            ax.barh(i, r[f"tsfc_{tag}_hi"], color=NAVY, height=0.62)
        ax.set_yticks(range(len(order))); ax.set_yticklabels([r["case"] for r in order], fontsize=7.6)
        ax.axvline(0, color="#222", lw=0.8); ax.set_xlabel("Change in TSFC (%)"); ax.set_title(ttl)
        ax.set_xlim(-5, 5)
    from matplotlib.patches import Patch
    axs[1].legend(handles=[Patch(color=ORANGE, label="parameter lowered"), Patch(color=NAVY, label="parameter raised")],
                  fontsize=7.5, loc="lower right")
    fig.tight_layout()
    save(fig, "fig6_tornado.png")


# ---------------------------------------------------------------- 7 Monte Carlo ------------------
def fig_mc():
    mc = res["monte_carlo"]
    fig, axs = plt.subplots(1, 3, figsize=(9.4, 3.4), gridspec_kw={"width_ratios": [1, 1, 1.25]})
    pub = res["published"]
    axs[0].hist(mc["samples"]["tsfc_to"], bins=40, color=NAVY, alpha=0.9)
    axs[0].axvspan(pub["tsfc_to_lo"], pub["tsfc_to_hi"], color=TEAL, alpha=0.25, label="published range")
    s = mc["summary"]["tsfc_to"]
    axs[0].axvline(s["p2_5"], color=ORANGE, ls="--"); axs[0].axvline(s["p97_5"], color=ORANGE, ls="--", label="95 % interval")
    axs[0].set_title("Takeoff TSFC"); axs[0].set_xlabel("kg/(kN h)"); axs[0].set_ylabel("Samples"); axs[0].legend(fontsize=7, loc="upper right")
    axs[1].hist(mc["samples"]["tsfc_cr"], bins=40, color=NAVY, alpha=0.9)
    axs[1].axvline(pub["tsfc_cr"], color=TEAL, lw=2.2, label="published 0.545")
    s = mc["summary"]["tsfc_cr"]
    axs[1].axvline(s["p2_5"], color=ORANGE, ls="--"); axs[1].axvline(s["p97_5"], color=ORANGE, ls="--")
    axs[1].set_title("Cruise TSFC"); axs[1].set_xlabel("kg/(kN h)"); axs[1].legend(fontsize=7, loc="upper right")
    names = list(mc["labels"])
    top = sorted(names, key=lambda k: -(mc["shares"]["tsfc_to"]["share"][k] + mc["shares"]["tsfc_cr"]["share"][k]))[:7]
    ypos = range(len(top))[::-1]
    h = 0.38
    axs[2].barh([y + h / 2 for y in ypos], [mc["shares"]["tsfc_to"]["share"][k] * 100 for k in top], h, color=NAVY, label="takeoff")
    axs[2].barh([y - h / 2 for y in ypos], [mc["shares"]["tsfc_cr"]["share"][k] * 100 for k in top], h, color=ORANGE, label="cruise")
    axs[2].set_yticks(list(ypos)); axs[2].set_yticklabels([mc["labels"][k] for k in top], fontsize=7.5)
    axs[2].set_xlabel("Share of TSFC variance (%)"); axs[2].set_title("What drives the spread"); axs[2].legend(fontsize=7.5)
    fig.tight_layout(w_pad=1.0)
    save(fig, "fig7_montecarlo.png")


# ---------------------------------------------------------------- 8 parametric -------------------
def fig_param():
    p = res["parametric"]
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.7))
    cols = {1450.0: TEAL, 1550.0: NAVY, 1650.0: ORANGE, 1250.0: TEAL, 1350.0: NAVY}
    for ax, key, tts, ttl in ((axs[0], "opr_tt4_to", (1450.0, 1550.0, 1650.0), "Takeoff (SLS)"),
                              (axs[1], "opr_tt4_cr", (1250.0, 1350.0, 1450.0), "Cruise (35 kft, M 0.80)")):
        colset = [TEAL, NAVY, ORANGE]
        for tt, col in zip(tts, colset):
            d = [r for r in p[key] if r["tt4"] == tt]
            ax.plot([r["fs"] for r in d], [r["tsfc"] for r in d], color=col, lw=1.8, label=f"Tt4 = {tt:.0f} K")
            for r in d:
                if r["opr"] in (20, 32, 44):
                    ax.plot(r["fs"], r["tsfc"], "o", color=col, ms=4)
                    ax.annotate(f"{r['opr']}", (r["fs"], r["tsfc"]), textcoords="offset points", xytext=(4, 3), fontsize=7, color=col)
        ax.set_xlabel("Specific thrust (N s/kg)"); ax.set_ylabel("TSFC (kg/(kN h))"); ax.set_title(ttl)
        ax.legend(fontsize=7.5)
    axs[0].text(0.03, 0.72, "dots mark OPR 20, 32, 44", transform=axs[0].transAxes, fontsize=7.5, color=GREY)
    fig.tight_layout()
    save(fig, "fig8_parametric.png")


def fig_bpr_mach():
    p = res["parametric"]
    fig, axs = plt.subplots(1, 2, figsize=(9.2, 3.4))
    b = p["bpr_cr"]
    axs[0].plot([r["bpr"] for r in b], [r["eta_th"] for r in b], color=NAVY, marker="o", label="thermal")
    axs[0].plot([r["bpr"] for r in b], [r["eta_p"] for r in b], color=ORANGE, marker="s", label="propulsive")
    axs[0].plot([r["bpr"] for r in b], [r["eta_o"] for r in b], color=TEAL, marker="^", label="overall")
    axs[0].set_xlabel("Bypass ratio (FPR held at 1.70)"); axs[0].set_ylabel("Efficiency"); axs[0].set_title("Cruise efficiencies vs bypass ratio")
    axs[0].legend(fontsize=8)
    ax2 = axs[0].twinx(); ax2.grid(False); ax2.spines["right"].set_visible(True)
    ax2.plot([r["bpr"] for r in b], [r["tsfc"] for r in b], color=GREY, ls="--", marker="x"); ax2.set_ylabel("TSFC (kg/(kN h)), dashed")
    m = p["mach_cr"]
    axs[1].plot([r["mach"] for r in m], [r["eta_th"] for r in m], color=NAVY, marker="o", label="thermal")
    axs[1].plot([r["mach"] for r in m], [r["eta_p"] for r in m], color=ORANGE, marker="s", label="propulsive")
    axs[1].plot([r["mach"] for r in m], [r["eta_o"] for r in m], color=TEAL, marker="^", label="overall")
    axs[1].set_xlabel("Flight Mach number at 35,000 ft"); axs[1].set_ylabel("Efficiency")
    axs[1].set_title("Efficiencies vs flight Mach (same corrected point)"); axs[1].legend(fontsize=8)
    fig.tight_layout()
    save(fig, "fig9_bpr_mach.png")


# ---------------------------------------------------------------- 10 failure modes ---------------
def fig_failure():
    fig, axs = plt.subplots(1, 4, figsize=(9.6, 3.2))
    t = res["tip_mach_curve"]
    axs[0].plot([r["n1_pct"] for r in t], [r["mach"] for r in t], color=NAVY, lw=2)
    axs[0].axhline(1.5, color=ORANGE, ls="--", lw=1.2); axs[0].axhline(1.35, color=RED, ls=":", lw=1.2)
    axs[0].text(61, 1.505, "1.50 typical upper bound", fontsize=6.8, color=ORANGE); axs[0].text(61, 1.355, "1.35 Week 3 limit", fontsize=6.8, color=RED)
    axs[0].set_xlabel("N1 (% of 5,000 rpm)"); axs[0].set_ylabel("Tip relative Mach"); axs[0].set_title("Fan tip")
    c = res["cooling_curve"]
    for tm, col in ((1100, TEAL), (1150, NAVY), (1200, ORANGE)):
        axs[1].plot([r["tt4"] for r in c], [r[f"phi_{tm}"] for r in c], color=col, label=f"metal limit {tm} K")
    axs[1].axhline(0.70, color=RED, ls="--"); axs[1].text(1405, 0.66, "available 0.70", fontsize=7, color=RED); axs[1].set_ylim(0.33, 0.74)
    axs[1].axvline(1550, color=GREY, ls=":")
    axs[1].set_xlabel("Tt4 (K)"); axs[1].set_ylabel("Cooling effectiveness needed"); axs[1].set_title("HPT cooling"); axs[1].legend(fontsize=6.8, loc="lower right")
    cl = res["cooling_loss"]
    axs[2].plot([r["phi"] for r in cl], [r["t_metal"] for r in cl], color=NAVY, marker="o")
    axs[2].axhline(1150, color=ORANGE, ls="--"); axs[2].text(0.55, 1165, "metal limit 1150 K", fontsize=7, color=ORANGE)
    axs[2].invert_xaxis(); axs[2].set_xticks([0.7, 0.5, 0.3, 0.0]); axs[2].set_xlabel("Cooling effectiveness"); axs[2].set_ylabel("Blade metal temperature (K)"); axs[2].set_title("Loss of cooling")
    xs, ys = [], []
    for tt4 in range(1380, 1701, 10):
        try:
            r = c4.solve(replace(v.DESIGN, tt4=float(tt4)), c4.Flight(), "variable"); xs.append(tt4); ys.append(r["npr_core"])
        except ValueError:
            pass
    axs[3].plot(xs, ys, color=NAVY, lw=2); axs[3].axhline(1.0, color=RED, ls="--")
    axs[3].axvline(res["tt4_min_core"], color=RED, ls=":"); axs[3].text(res["tt4_min_core"] + 25, 1.25, f"core thrust\nlost below\n{res['tt4_min_core']:.0f} K", fontsize=7, color=RED)
    axs[3].set_xlabel("Tt4 (K)"); axs[3].set_ylabel("Core nozzle pressure ratio"); axs[3].set_title("Core power margin")
    fig.tight_layout()
    save(fig, "fig10_failure.png")


# ---------------------------------------------------------------- 11 change log ------------------
def fig_changelog():
    steps = res["change_log"]
    fig, ax = plt.subplots(figsize=(9.2, 3.3))
    labels = ["Week 3\nrevised case", "1  Real-gas\ncp(T)", "2  Published\nBPR, OPR", "3  Tt4 =\n1550 K", "4  Typical\nM2, nu", "5  Airflow\ncalibrated"]
    vals = [s_["tsfc"] for s_ in steps]
    ax.axhspan(res["published"]["tsfc_to_lo"], res["published"]["tsfc_to_hi"], color=TEAL, alpha=0.18)
    ax.text(5.35, res["published"]["tsfc_to_hi"] + 0.12, "published range 33.3 to 36.1", ha="right", fontsize=7.5, color=TEAL)
    ax.plot(range(len(vals)), vals, color=NAVY, lw=1.6, marker="o", ms=8, zorder=3)
    for i, val in enumerate(vals):
        ax.text(i, val + 0.35, f"{val:.2f}", ha="center", fontsize=9, fontweight="bold", color=NAVY)
        if i > 0 and abs(val - vals[i - 1]) > 0.005:
            d = val - vals[i - 1]
            ax.text(i - 0.5, (val + vals[i - 1]) / 2 + (0.5 if d < 0 else -0.5), f"{d:+.2f}", ha="center", fontsize=8.2, color=TEAL if d < 0 else ORANGE, fontweight="bold")
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(31.5, 38.5); ax.set_ylabel("Takeoff TSFC (kg/(kN h))")
    ax.set_title("How each model revision moved takeoff TSFC")
    save(fig, "fig11_changelog.png")


if __name__ == "__main__":
    fig_workflow(); fig_layout(); fig_stations(); fig_validation(); fig_gas(); fig_tornado(); fig_mc()
    fig_param(); fig_bpr_mach(); fig_failure(); fig_changelog()
