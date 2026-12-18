"""Week 4 consolidated cycle and sizing model: separate-flow, two-spool, high-bypass turbofan.

One file, no UI code, standard library only. Everything in the Week 4 dossier is produced by
calling `solve()` from this module (see validate.py).

Units: SI. Pressures in Pa inside the solver, kPa in reported tables. Temperatures K.
Thrust N inside the solver (kN in reports). TSFC in kg/(kN.h).

What this model is
------------------
A one-dimensional, steady, design-point cycle with component isentropic efficiencies, HPC cooling
bleed returned after the HPT rotor, convergent nozzles with a velocity coefficient, a station
table sized by continuity, and first-order failure-mode checks.

Two gas models
--------------
"constant"  : cp and gamma fixed per gas (air 1005 / 1.40, hot gas 1148 / 1.33). Hand-checkable.
"variable"  : cp(T) and cp(T, f) from quartic fits to Cantera / GRI-Mech 3.0 thermo data
              (see tools/fit_gas_properties.py). Used to measure the gas-model error.

Off-design
----------
There are no component maps. An off-design point is the *same corrected operating point*:
Tt4/Tt2 and the pressure ratios are held at their design values and airflow follows corrected
flow. This is a first-order similarity assumption and is the largest model-form limitation at
climb and cruise. See Section 9 of the dossier.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

# ----------------------------------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------------------------------
R = 287.0                      # J/(kg K), same value used in Weeks 2 and 3
G0 = 9.80665
T_SL, P_SL = 288.15, 101325.0
LHV = 43.1e6                   # J/kg, Jet-A (value used in Weeks 1 to 3)
F_STOICH = 0.0676              # stoichiometric fuel-air ratio, Jet-A (approx.)
T_REF = 298.15                 # reference for sensible enthalpy in the variable-property model

CONST = {"cp_a": 1005.0, "g_a": 1.40, "cp_g": 1148.0, "g_g": 1.33}

# cp(T) = sum a_k (T/1000)^k, J/(kg K). From tools/fit_gas_properties.py (Cantera 3.2, GRI-Mech 3.0).
GAS_FIT = {
    "air": [997.2076534387525, -108.76020458567928, 504.9753931694305, -316.11263794876044,
            61.11893481027416],
    "X": [897.2646679363705, 3917.183166039371, -2779.0393596390763, 1235.5592230998313,
          -225.79280214372034],
}

N_PER_LBF = 4.4482216
LB_PER_LBF_H_TO_KG_KN_H = 0.45359237 / (N_PER_LBF / 1000)   # 1 lb/(lbf h) in kg/(kN h) = 101.97


# ----------------------------------------------------------------------------------------------
# Atmosphere
# ----------------------------------------------------------------------------------------------
def isa(alt_m: float, d_isa: float = 0.0):
    """ICAO standard atmosphere to 20 km: returns (T [K], P [Pa])."""
    h = min(max(alt_m, 0.0), 20000.0)
    if h <= 11000.0:
        t = T_SL - 0.0065 * h
        p = P_SL * (t / T_SL) ** (G0 / (0.0065 * R))
    else:
        t11 = 216.65
        p11 = P_SL * (t11 / T_SL) ** (G0 / (0.0065 * R))
        t, p = t11, p11 * math.exp(-G0 * (h - 11000.0) / (R * t11))
    return t + d_isa, p


# ----------------------------------------------------------------------------------------------
# Gas models
# ----------------------------------------------------------------------------------------------
def _poly(c, x):
    return sum(a * x ** k for k, a in enumerate(c))


def _poly_h(c, T):   # integral of cp dT from T_REF, J/kg
    x, x0 = T / 1000.0, T_REF / 1000.0
    return 1000.0 * sum(a * (x ** (k + 1) - x0 ** (k + 1)) / (k + 1) for k, a in enumerate(c))


def _poly_phi(c, T):  # integral of cp/T dT from T_REF, J/(kg K)
    x, x0 = T / 1000.0, T_REF / 1000.0
    s = c[0] * math.log(x / x0)
    for k in range(1, len(c)):
        s += c[k] * (x ** k - x0 ** k) / k
    return s


class Gas:
    """Thermodynamic properties of air (f = 0) or burnt gas (f = fuel kg per kg of air).

    h(T, f) is the sensible enthalpy per kg of *gas* and phi(T, f) the entropy function, so that
    the isentropic relation is phi(T2) - phi(T1) = R ln(P2/P1).
    """

    def __init__(self, model: str = "constant"):
        if model not in ("constant", "variable"):
            raise ValueError("gas model must be 'constant' or 'variable'")
        self.model = model

    # --- properties --------------------------------------------------------------------------
    def cp(self, T, f=0.0, hot=False):
        if self.model == "constant":
            return CONST["cp_g"] if hot else CONST["cp_a"]
        x = T / 1000.0
        return (_poly(GAS_FIT["air"], x) + f * _poly(GAS_FIT["X"], x)) / (1 + f)

    def h(self, T, f=0.0, hot=False):
        if self.model == "constant":
            return self.cp(T, f, hot) * T          # absolute, as in the Week 2 and 3 formulas
        return (_poly_h(GAS_FIT["air"], T) + f * _poly_h(GAS_FIT["X"], T)) / (1 + f)

    def phi(self, T, f=0.0, hot=False):
        if self.model == "constant":
            return self.cp(T, f, hot) * math.log(T)
        return (_poly_phi(GAS_FIT["air"], T) + f * _poly_phi(GAS_FIT["X"], T)) / (1 + f)

    def gamma(self, T, f=0.0, hot=False):
        if self.model == "constant":
            return CONST["g_g"] if hot else CONST["g_a"]
        cp = self.cp(T, f, hot)
        return cp / (cp - R)

    # --- inversions --------------------------------------------------------------------------
    def T_from_h(self, h, f=0.0, hot=False, lo=150.0, hi=3000.0):
        if self.model == "constant":
            return h / self.cp(0, f, hot)
        return _bisect(lambda T: self.h(T, f) - h, lo, hi)

    def T_from_phi(self, ph, f=0.0, hot=False, lo=150.0, hi=3000.0):
        if self.model == "constant":
            return math.exp(ph / self.cp(0, f, hot))
        return _bisect(lambda T: self.phi(T, f) - ph, lo, hi)

    def isentropic_T(self, T1, pr, f=0.0, hot=False):
        """Exit temperature of an isentropic process with total pressure ratio pr."""
        if self.model == "constant":
            g = self.gamma(T1, f, hot)
            return T1 * pr ** ((g - 1) / g)
        return self.T_from_phi(self.phi(T1, f) + R * math.log(pr), f)

    def pressure_ratio(self, T1, T2, f=0.0, hot=False):
        """Pressure ratio of the isentropic path between two temperatures."""
        if self.model == "constant":
            g = self.gamma(T1, f, hot)
            return (T2 / T1) ** (g / (g - 1))
        return math.exp((self.phi(T2, f) - self.phi(T1, f)) / R)


def _bisect(fn, lo, hi, tol=1e-9, it=200):
    flo = fn(lo)
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = fn(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


# ----------------------------------------------------------------------------------------------
# Inputs
# ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Engine:
    """Engine design inputs (all at the reference sea-level static point)."""
    m_ref: float = 300.0       # total inlet mass flow at SLS, kg/s
    bpr: float = 5.4
    opr: float = 32.0          # Pt3 / Pt2
    fpr: float = 1.70
    tt4: float = 1650.0        # K at the reference point
    eta_fan: float = 0.92
    eta_hpc: float = 0.90
    eta_hpt: float = 0.91
    eta_lpt: float = 0.93
    eta_b: float = 0.995
    eta_m: float = 0.99
    pi_inlet: float = 0.99
    pi_burner: float = 0.95
    pi_duct: float = 0.98      # bypass duct and core exhaust duct
    cv: float = 0.985          # nozzle velocity coefficient
    bleed: float = 0.0         # HPC cooling bleed as a fraction of core flow
    # geometry used for sizing and failure-mode checks
    m2: float = 0.50           # fan-face Mach number
    kb: float = 1.00           # blockage factor
    nu: float = 0.32           # fan hub-to-tip ratio
    n1_rpm: float = 5000.0     # 100 % N1, CFM56-5B
    n2_rpm: float = 14460.0    # 100 % N2, CFM56-5B

    def validate(self):
        lim = {"m_ref": (50, 900), "bpr": (0, 14), "opr": (5, 60), "fpr": (1.05, 2.5),
               "tt4": (1000, 2100), "eta_fan": (0.6, 1), "eta_hpc": (0.6, 1),
               "eta_hpt": (0.6, 1), "eta_lpt": (0.6, 1), "eta_b": (0.8, 1), "eta_m": (0.9, 1),
               "pi_inlet": (0.9, 1), "pi_burner": (0.85, 1), "pi_duct": (0.9, 1),
               "cv": (0.9, 1), "bleed": (0, 0.2), "m2": (0.2, 0.9), "kb": (0.8, 1),
               "nu": (0.1, 0.6)}
        for k, (lo, hi) in lim.items():
            v = getattr(self, k)
            if not lo <= v <= hi:
                raise ValueError(f"{k} = {v} is outside {lo} to {hi}. Check the units.")
        if self.opr <= self.fpr:
            raise ValueError("OPR must exceed the fan pressure ratio")


@dataclass(frozen=True)
class Flight:
    alt_m: float = 0.0
    mach: float = 0.0
    d_isa: float = 0.0
    tt4: float | None = None   # K. None means: hold Tt4/Tt2 at its design value (same corrected point)


# ----------------------------------------------------------------------------------------------
# Station and nozzle helpers
# ----------------------------------------------------------------------------------------------
def static_state(gas: Gas, tt, pt, mach, f=0.0, hot=False):
    """Static T, P from total state and Mach number (variable gamma handled by iteration)."""
    if gas.model == "constant":
        g = gas.gamma(tt, f, hot)
        fac = 1 + (g - 1) / 2 * mach ** 2
        ts = tt / fac
        ps = pt / fac ** (g / (g - 1))
        return ts, ps, mach * math.sqrt(g * R * ts)
    ts = tt
    for _ in range(60):
        g = gas.gamma(ts, f)
        a = math.sqrt(g * R * ts)
        v = mach * a
        ts_new = gas.T_from_h(gas.h(tt, f) - v * v / 2, f)
        if abs(ts_new - ts) < 1e-9:
            break
        ts = ts_new
    ps = pt / gas.pressure_ratio(ts, tt, f)
    return ts, ps, mach * math.sqrt(gas.gamma(ts, f) * R * ts)


def nozzle(gas: Gas, tt, pt, p0, f=0.0, hot=False):
    """Convergent nozzle. Returns dict(M, Ts, Ps, V, rho, choked). V is the isentropic velocity."""
    if pt <= p0 * 1.0001:
        raise ValueError("Nozzle total pressure is not above ambient: no thrust possible.")
    if gas.model == "constant":
        g = gas.gamma(tt, f, hot)
        crit = ((g + 1) / 2) ** (g / (g - 1))
        if pt / p0 >= crit:
            m = 1.0
            ts, ps, v = static_state(gas, tt, pt, 1.0, f, hot)
            choked = True
        else:
            m = math.sqrt(2 / (g - 1) * ((pt / p0) ** ((g - 1) / g) - 1))
            ts, ps, v = static_state(gas, tt, pt, m, f, hot)
            ps = p0
            choked = False
        return {"M": m, "Ts": ts, "Ps": ps, "V": v, "rho": ps / (R * ts), "choked": choked}
    # variable properties: find the expansion to ambient; if it is supersonic, hold Ps at the throat
    def expand(ts):
        return gas.h(tt, f) - gas.h(ts, f)
    ts_amb = gas.isentropic_T(tt, p0 / pt, f)
    v_amb = math.sqrt(2 * expand(ts_amb))
    a_amb = math.sqrt(gas.gamma(ts_amb, f) * R * ts_amb)
    if v_amb < a_amb:
        return {"M": v_amb / a_amb, "Ts": ts_amb, "Ps": p0, "V": v_amb,
                "rho": p0 / (R * ts_amb), "choked": False}
    ts = _bisect(lambda t: 2 * expand(t) - gas.gamma(t, f) * R * t, 150.0, tt - 1e-6)
    ps = pt / gas.pressure_ratio(ts, tt, f)
    v = math.sqrt(2 * expand(ts))
    return {"M": 1.0, "Ts": ts, "Ps": ps, "V": v, "rho": ps / (R * ts), "choked": True}


# ----------------------------------------------------------------------------------------------
# The cycle
# ----------------------------------------------------------------------------------------------
STATION_MACH = {"13": 0.45, "25": 0.45, "3": 0.30, "4": 0.12, "45": 0.30, "5": 0.45}
V_REF, TAU_RES = 21.5, 0.017       # combustor reference velocity (m/s) and length-sizing time (s)


def solve(eng: Engine, flight: Flight = Flight(), gas_model="constant") -> dict:
    """Solve one operating point. Raises ValueError if the inputs cannot give a valid cycle.

    gas_model is "constant", "variable", or a Gas instance (used by tools/crosscheck_cantera.py).
    """
    eng.validate()
    gas = gas_model if isinstance(gas_model, Gas) else Gas(gas_model)
    gas_model = gas.model
    t0, p0 = isa(flight.alt_m, flight.d_isa)
    a0 = math.sqrt(1.4 * R * t0)
    v0 = flight.mach * a0

    # --- freestream and inlet -------------------------------------------------------------
    if gas_model == "constant":
        tt0 = t0 * (1 + 0.2 * flight.mach ** 2)
        pt0 = p0 * (1 + 0.2 * flight.mach ** 2) ** 3.5
    else:
        tt0 = gas.T_from_h(gas.h(t0) + v0 ** 2 / 2)
        pt0 = p0 * gas.pressure_ratio(t0, tt0)
    tt2, pt2 = tt0, eng.pi_inlet * pt0

    # reference point (SLS static) for corrected-flow scaling and the Tt4/Tt2 rule
    tt2_ref, pt2_ref = T_SL, eng.pi_inlet * P_SL
    m = eng.m_ref * (pt2 / pt2_ref) / math.sqrt(tt2 / tt2_ref)
    tt4 = flight.tt4 if flight.tt4 is not None else eng.tt4 * tt2 / tt2_ref

    m_core = m / (1 + eng.bpr)
    m_byp = m - m_core
    m_bleed = eng.bleed * m_core
    m_burn = m_core - m_bleed

    # --- fan, compressor ------------------------------------------------------------------
    pt13 = eng.fpr * pt2
    t13s = gas.isentropic_T(tt2, eng.fpr)
    tt13 = gas.T_from_h(gas.h(tt2) + (gas.h(t13s) - gas.h(tt2)) / eng.eta_fan)
    pt3 = eng.opr * pt2
    t3s = gas.isentropic_T(tt13, pt3 / pt13)
    tt3 = gas.T_from_h(gas.h(tt13) + (gas.h(t3s) - gas.h(tt13)) / eng.eta_hpc)
    tt3_ideal = t3s
    w_fan = m * (gas.h(tt13) - gas.h(tt2))
    w_hpc = m_core * (gas.h(tt3) - gas.h(tt13))

    # --- combustor (energy balance on the burned stream) ----------------------------------
    if tt4 <= tt3:
        raise ValueError("Tt4 must exceed the compressor exit temperature.")
    if gas_model == "constant":
        f_b = (CONST["cp_g"] * tt4 - CONST["cp_a"] * tt3) / (eng.eta_b * LHV - CONST["cp_g"] * tt4)
    else:
        f_b = 0.02
        for _ in range(100):
            f_new = (gas.h(tt4, f_b) * (1 + f_b) - gas.h(tt3)) / (eng.eta_b * LHV)
            if abs(f_new - f_b) < 1e-12:
                break
            f_b = f_new
    if not 0 < f_b < F_STOICH:
        raise ValueError(f"Fuel-air ratio {f_b:.4f} is outside 0 to stoichiometric.")
    m_fuel = f_b * m_burn
    m_hpt = m_burn + m_fuel
    m_gas = m_hpt + m_bleed
    f_mix = m_fuel / (m_burn + m_bleed)         # fuel per kg of air in the mixed stream
    pt4 = eng.pi_burner * pt3

    # --- HPT -------------------------------------------------------------------------------
    w_hpt = w_hpc / eng.eta_m
    h4 = gas.h(tt4, f_b, True)
    h45r = h4 - w_hpt / m_hpt
    t45r = gas.T_from_h(h45r, f_b, True)
    t45s = gas.T_from_h(h4 - (h4 - h45r) / eng.eta_hpt, f_b, True)
    if t45s <= 0 or t45r <= 0:
        raise ValueError("HPT cannot drive the compressor at these inputs.")
    pt45 = pt4 / gas.pressure_ratio(t45s, tt4, f_b, True)

    # --- mix cooling air back in -----------------------------------------------------------
    if gas_model == "constant":
        tt45 = (m_hpt * CONST["cp_g"] * t45r + m_bleed * CONST["cp_a"] * tt3) / (m_gas * CONST["cp_g"])
    else:
        target = m_hpt * gas.h(t45r, f_b) + m_bleed * gas.h(tt3)
        tt45 = _bisect(lambda t: m_gas * gas.h(t, f_mix) - target, 300.0, 2500.0)

    # --- LPT -------------------------------------------------------------------------------
    w_lpt = w_fan / eng.eta_m
    h45 = gas.h(tt45, f_mix, True)
    h5 = h45 - w_lpt / m_gas
    tt5 = gas.T_from_h(h5, f_mix, True)
    t5s = gas.T_from_h(h45 - (h45 - h5) / eng.eta_lpt, f_mix, True)
    if t5s <= 0 or tt5 <= 0:
        raise ValueError("LPT cannot drive the fan at these inputs.")
    pt5 = pt45 / gas.pressure_ratio(t5s, tt45, f_mix, True)

    # --- nozzles ---------------------------------------------------------------------------
    pt7, pt8 = eng.pi_duct * pt5, eng.pi_duct * pt13
    nz9 = nozzle(gas, tt5, pt7, p0, f_mix, True)
    nz8 = nozzle(gas, tt13, pt8, p0)
    a9 = m_gas / (nz9["rho"] * nz9["V"])
    a8 = m_byp / (nz8["rho"] * nz8["V"])
    fg9 = m_gas * eng.cv * nz9["V"] + (nz9["Ps"] - p0) * a9
    fg8 = m_byp * eng.cv * nz8["V"] + (nz8["Ps"] - p0) * a8
    ram = m * v0
    f_net = fg9 + fg8 - ram

    # --- performance -----------------------------------------------------------------------
    c9 = fg9 / m_gas
    c8 = fg8 / m_byp
    ke = 0.5 * m_gas * c9 ** 2 + 0.5 * m_byp * c8 ** 2 - 0.5 * m * v0 ** 2
    eta_th = ke / (m_fuel * LHV)
    eta_p = f_net * v0 / ke if ke > 0 else 0.0

    # --- station table and sizing -----------------------------------------------------------
    st = {}

    def add(key, mach, tt, pt, mdot, f=0.0, hot=False):
        ts, ps, v = static_state(gas, tt, pt, mach, f, hot)
        rho = ps / (R * ts)
        st[key] = {"M": mach, "Tt": tt, "Pt": pt / 1000, "Ts": ts, "Ps": ps / 1000, "rho": rho,
                   "V": v, "mdot": mdot, "A": mdot / (rho * v)}

    add("2", eng.m2, tt2, pt2, m)
    add("13", STATION_MACH["13"], tt13, pt13, m_byp)
    add("25", STATION_MACH["25"], tt13, pt13, m_core)
    add("3", STATION_MACH["3"], tt3, pt3, m_core)
    add("4", STATION_MACH["4"], tt4, pt4, m_hpt, f_b, True)
    add("45", STATION_MACH["45"], tt45, pt45, m_gas, f_mix, True)
    add("5", STATION_MACH["5"], tt5, pt5, m_gas, f_mix, True)
    st["9"] = {"M": nz9["M"], "Tt": tt5, "Pt": pt7 / 1000, "Ts": nz9["Ts"], "Ps": nz9["Ps"] / 1000,
               "rho": nz9["rho"], "V": nz9["V"], "mdot": m_gas, "A": a9}
    st["8"] = {"M": nz8["M"], "Tt": tt13, "Pt": pt8 / 1000, "Ts": nz8["Ts"], "Ps": nz8["Ps"] / 1000,
               "rho": nz8["rho"], "V": nz8["V"], "mdot": m_byp, "A": a8}

    a2_geom = st["2"]["A"] / eng.kb
    d_fan = math.sqrt(4 * a2_geom / (math.pi * (1 - eng.nu ** 2)))
    a2_sound = math.sqrt(gas.gamma(st["2"]["Ts"]) * R * st["2"]["Ts"])

    def tip_mach(n1_frac):
        u = math.pi * d_fan * eng.n1_rpm * n1_frac / 60
        return math.hypot(u, st["2"]["V"]) / a2_sound

    return {
        "engine": eng, "flight": flight, "gas": gas_model,
        "ambient": {"T0": t0, "P0": p0 / 1000, "V0": v0, "Tt2": tt2, "Pt2": pt2 / 1000},
        "m": m, "m_core": m_core, "m_byp": m_byp, "m_bleed": m_bleed, "m_fuel": m_fuel,
        "m_gas": m_gas, "f_burner": f_b, "f_mix": f_mix, "tt4_used": tt4,
        "tt3": tt3, "tt3_isentropic": tt3_ideal, "tt13": tt13, "tt45": tt45, "tt5": tt5,
        "pt3": pt3 / 1000, "pt4": pt4 / 1000, "pt45": pt45 / 1000, "pt5": pt5 / 1000,
        "w_fan": w_fan / 1e6, "w_hpc": w_hpc / 1e6, "w_hpt": w_hpt / 1e6, "w_lpt": w_lpt / 1e6,
        "npr_core": pt7 / p0, "npr_byp": pt8 / p0,
        "core_choked": nz9["choked"], "byp_choked": nz8["choked"],
        "thrust_core": fg9 / 1000, "thrust_byp": fg8 / 1000, "ram_drag": ram / 1000,
        "thrust": f_net / 1000,
        "tsfc": m_fuel * 3600 / (f_net / 1000),
        "specific_thrust": f_net / m,
        "eta_th": eta_th, "eta_p": eta_p, "eta_o": eta_th * eta_p,
        "stations": st, "A2_geom": a2_geom, "D_fan": d_fan, "A9": a9, "A8": a8,
        "D9": math.sqrt(4 * a9 / math.pi),
        "tip_mach": tip_mach, "a2_sound": a2_sound,
        "phi_equivalence": f_b / F_STOICH,
    }


# ----------------------------------------------------------------------------------------------
# Failure-mode checks (first-order, design point)
# ----------------------------------------------------------------------------------------------
HPT_MEAN_RADIUS, BLADE_DENSITY, BLADE_TAPER = 0.28, 8220.0, 0.72
CASE_RADIUS, CASE_THICKNESS = 0.32, 0.004


def failure_modes(res: dict, tip_limit: float = 1.5, blade_metal_limit: float = 1150.0,
                  cooling_eff_max: float = 0.70) -> dict:
    """Margins for the failure modes the model can address. Limits are stated assumptions."""
    eng, st = res["engine"], res["stations"]
    omega = 2 * math.pi * eng.n2_rpm / 60
    h_blade = st["4"]["A"] / (2 * math.pi * HPT_MEAN_RADIUS)
    sigma_c = BLADE_DENSITY * omega ** 2 * HPT_MEAN_RADIUS * h_blade * BLADE_TAPER / 1e6   # MPa
    sigma_hoop = st["3"]["Ps"] * 1000 * CASE_RADIUS / CASE_THICKNESS / 1e6                  # MPa
    tg, tc = res["tt4_used"], res["tt3"]
    phi_req = (tg - blade_metal_limit) / (tg - tc)      # cooling effectiveness needed
    return {
        "tip_mach_100": res["tip_mach"](1.0), "tip_limit": tip_limit,
        "n1_max_pct": max((p for p in range(60, 106) if res["tip_mach"](p / 100) <= tip_limit),
                          default=0),
        "blade_stress_MPa": sigma_c, "blade_height_mm": h_blade * 1000,
        "hoop_stress_MPa": sigma_hoop,
        "cooling_eff_required": phi_req, "cooling_eff_available": cooling_eff_max,
        "cooling_margin": cooling_eff_max - phi_req,
        "equivalence_ratio": res["phi_equivalence"],
        "combustor_ref_area": res["m_core"] / (st["3"]["rho"] * V_REF),
        "combustor_length": V_REF * TAU_RES,
        "core_choked": res["core_choked"], "npr_core": res["npr_core"],
    }


def percent_error(value, reference):
    return (value - reference) / reference * 100.0


def tsfc_to_lb(tsfc_kg_kn_h):
    """kg/(kN h) to lb/(lbf h)."""
    return tsfc_kg_kn_h / LB_PER_LBF_H_TO_KG_KN_H
