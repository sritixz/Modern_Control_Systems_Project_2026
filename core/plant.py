"""Nonlinear Solar-Powered Pumped Hydro Energy Storage (PHES) plant model.

State vector:
    x = [h_u, h_l, omega]^T
        h_u   : Upper reservoir water level (m)
        h_l   : Lower reservoir water level (m)
        omega : Turbine-generator rotational speed (rad/s)

Manipulated inputs:
    u = [u_p, a_t]^T
        u_p : Normalized pump command in [0, 1]
        a_t : Normalized turbine gate opening in [0, 1]

Disturbances:
    d = [P_solar, P_load]^T
        P_solar : Available solar PV electrical power (W)
        P_load  : Electrical load demand (W)

Note: Parameters are illustrative pilot/lab-scale PHES digital-twin values
(no PHES MATLAB source file was present in this repository).
"""
from dataclasses import dataclass, asdict
import numpy as np
from scipy.integrate import trapezoid


@dataclass
class Params:
    # Reservoir geometry
    Au: float = 4.0          # Upper reservoir cross-sectional area (m^2)
    Al: float = 4.0          # Lower reservoir cross-sectional area (m^2)
    Hu: float = 2.0          # Upper reservoir maximum height (m)
    Hl: float = 2.0          # Lower reservoir maximum height (m)
    hu_min: float = 0.10     # Minimum safe upper reservoir level (m)
    hl_min: float = 0.10     # Minimum safe lower reservoir level (m)

    # Hydraulic elevation & physical constants
    H_elev: float = 15.0     # Base elevation difference between reservoir floors (m)
    rho: float = 1000.0      # Water density (kg/m^3)
    g: float = 9.81          # Gravitational acceleration (m/s^2)

    # Pump & turbine-generator ratings
    Qp_max: float = 0.0055   # Rated pump flow at nominal head (m^3/s)
    Qt_max: float = 0.0055   # Rated turbine flow at nominal head (m^3/s)
    eta_p: float = 0.78      # Pump + motor combined efficiency (-)
    eta_t: float = 0.82      # Hydro turbine hydraulic efficiency (-)
    eta_g: float = 0.90      # Electrical generator efficiency (-)

    # Rotational dynamics: J * d(omega)/dt = T_t - T_g - B_m * omega
    J: float = 0.25          # Turbine-generator moment of inertia (kg*m^2)
    B_m: float = 0.02        # Viscous mechanical friction coefficient (N*m*s/rad)
    k_g: float = 0.16        # Generator electromagnetic load torque constant (N*m*s/rad)
    omega_max: float = 150.0 # Maximum safe rotational speed (rad/s)
    omega_cut: float = 2.0   # Regularization speed for smooth torque near zero (rad/s)

    # Nominal operating point (used for Jacobian linearization & observer)
    hu0: float = 1.00        # Nominal upper reservoir level (m)
    hl0: float = 1.00        # Nominal lower reservoir level (m)
    omega0: float = 55.0     # Nominal turbine-generator speed (rad/s)
    up0: float = 0.0         # Nominal pump command (-)
    at0: float = 0.50        # Nominal turbine gate opening (-)
    P_solar0: float = 800.0  # Nominal solar power (W)
    P_load0: float = 400.0   # Nominal electrical load (W)


def net_head(h_u: float, h_l: float, p: Params) -> float:
    """Available net hydraulic head (m) between upper and lower reservoirs."""
    return max(1.0, p.H_elev + h_u - h_l)


def stored_energy_J(h_u: float, h_l: float, p: Params) -> float:
    """Gravitational potential energy (J) stored in usable upper-reservoir water."""
    h_eff = max(0.0, h_u - p.hu_min)
    if h_eff <= 0.0:
        return 0.0
    vol = p.Au * h_eff
    avg_head = p.H_elev + 0.5 * (h_u + p.hu_min) - h_l
    return max(0.0, p.rho * p.g * vol * avg_head)


def stored_energy_Wh(h_u: float, h_l: float, p: Params) -> float:
    """Stored gravitational potential energy in Watt-hours (Wh)."""
    return stored_energy_J(h_u, h_l, p) / 3600.0


def flows_and_powers(x, u, p: Params):
    """Compute hydraulic flows (Q_p, Q_t) and electrical/mechanical powers.

    Returns dict with Q_p, Q_t, H_net, P_hyd, P_pump, P_gen, T_t, T_g.
    """
    h_u, h_l, omega = map(float, x)
    h_u = float(np.clip(h_u, 0.0, p.Hu))
    h_l = float(np.clip(h_l, 0.0, p.Hl))
    omega = float(np.clip(omega, 0.0, p.omega_max))

    u_p = float(np.clip(u[0], 0.0, 1.0))
    a_t = float(np.clip(u[1], 0.0, 1.0))

    H_net = net_head(h_u, h_l, p)
    H_nom = p.H_elev

    # Pumping flow (blocked if lower reservoir is at minimum or upper is full)
    if h_l <= p.hl_min + 1e-6 or h_u >= p.Hu - 1e-6:
        Q_p = 0.0
    else:
        Q_p = p.Qp_max * u_p * np.sqrt(H_nom / H_net)

    # Turbine discharge flow (blocked if upper reservoir is at minimum or lower is full)
    if h_u <= p.hu_min + 1e-6 or h_l >= p.Hl - 1e-6:
        Q_t = 0.0
    else:
        Q_t = p.Qt_max * a_t * np.sqrt(H_net / H_nom)

    # Hydraulic power of turbine discharge (W)
    P_hyd = p.rho * p.g * Q_t * H_net

    # Electrical power consumed by pump (W)
    P_pump = (p.rho * p.g * Q_p * H_net) / p.eta_p if Q_p > 0.0 else 0.0

    # Turbine mechanical torque & generator electromagnetic torque (N*m)
    omega_eff = np.sqrt(omega ** 2 + p.omega_cut ** 2)
    T_t = (p.eta_t * P_hyd) / omega_eff if Q_t > 0.0 else 0.0
    T_g = p.k_g * omega if omega > 1e-4 else 0.0

    # Generated electrical power (W): strictly 0 when Q_t == 0 and omega == 0
    P_gen = p.eta_g * T_g * omega if (Q_t > 0.0 or omega > 0.1) else 0.0
    if Q_t <= 1e-9 and omega <= 0.1:
        P_gen = 0.0

    return {
        "Q_p": Q_p,
        "Q_t": Q_t,
        "H_net": H_net,
        "P_hyd": P_hyd,
        "P_pump": P_pump,
        "P_gen": P_gen,
        "T_t": T_t,
        "T_g": T_g,
    }


def rhs(t, x, u, d, p: Params):
    """Nonlinear continuous-time state derivatives dx/dt = f(x, u, d)."""
    h_u, h_l, omega = map(float, x)
    fp = flows_and_powers([h_u, h_l, omega], u, p)
    Q_p, Q_t = fp["Q_p"], fp["Q_t"]

    dh_u = (Q_p - Q_t) / p.Au
    dh_l = (Q_t - Q_p) / p.Al

    # Enforce reservoir boundary clamping
    if h_u <= 0.0 and dh_u < 0.0:
        dh_u = 0.0
    if h_u >= p.Hu and dh_u > 0.0:
        dh_u = 0.0
    if h_l <= 0.0 and dh_l < 0.0:
        dh_l = 0.0
    if h_l >= p.Hl and dh_l > 0.0:
        dh_l = 0.0

    domega = (fp["T_t"] - fp["T_g"] - p.B_m * max(omega, 0.0)) / p.J
    if omega <= 0.0 and domega < 0.0:
        domega = 0.0
    if omega >= p.omega_max and domega > 0.0:
        domega = 0.0

    return np.array([dh_u, dh_l, domega], dtype=float)


def rk4_step(t, x, u, d, p: Params, dt: float):
    """Fixed-step 4th-order Runge-Kutta integration step."""
    f = lambda tt, xx: rhs(tt, xx, u, d, p)
    k1 = f(t, x)
    k2 = f(t + 0.5 * dt, x + 0.5 * dt * k1)
    k3 = f(t + 0.5 * dt, x + 0.5 * dt * k2)
    k4 = f(t + dt, x + dt * k3)
    xn = x + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    xn[0] = np.clip(xn[0], 0.0, p.Hu)
    xn[1] = np.clip(xn[1], 0.0, p.Hl)
    xn[2] = np.clip(xn[2], 0.0, p.omega_max)
    return xn


def _build_profiles(t: np.ndarray, config: dict, p: Params):
    """Build deterministic disturbance [P_solar, P_load] and reference profiles."""
    n = len(t)
    tf = float(t[-1])
    exp = config.get("experiment", "Normal Solar-to-Hydro Cycle")

    P_solar = np.full(n, float(config.get("P_solar", p.P_solar0)), dtype=float)
    P_load = np.full(n, float(config.get("P_load", p.P_load0)), dtype=float)
    refs = np.tile(np.array(config.get("setpoints", [p.hu0, p.hl0, p.omega0]), dtype=float), (n, 1))

    if exp == "Normal Solar-to-Hydro Cycle":
        # Sunny charging phase followed by evening/cloud discharge phase
        p_high = float(config.get("solar_high", 1100.0))
        p_low = float(config.get("solar_low", 100.0))
        load_nom = float(config.get("P_load", 350.0))
        t_switch = float(config.get("switch_time", 0.5 * tf))
        P_solar[t < t_switch] = p_high
        P_solar[t >= t_switch] = p_low
        P_load[:] = load_nom
        refs[:, 0] = np.where(t < t_switch, float(config.get("hu_charge_sp", 1.35)), float(config.get("hu_discharge_sp", 0.70)))
    elif exp == "Sudden Solar Drop & Load Disturbance":
        t_dist = float(config.get("disturbance_time", 0.33 * tf))
        P_solar[t < t_dist] = float(config.get("solar_before", 950.0))
        P_solar[t >= t_dist] = float(config.get("solar_after", 150.0))
        P_load[t < t_dist] = float(config.get("load_before", 400.0))
        P_load[t >= t_dist] = float(config.get("load_after", 650.0))
    elif exp == "Setpoint Tracking":
        t_step1 = float(config.get("setpoint_step_time", 0.25 * tf))
        t_step2 = float(config.get("setpoint_step2_time", 0.65 * tf))
        sp_init = float(config.get("sp_initial", 0.90))
        sp_high = float(config.get("step_value", 1.35))
        sp_low = float(config.get("step2_value", 0.95))
        refs[:, 0] = sp_init
        refs[t >= t_step1, 0] = sp_high
        if config.get("enable_second_step", True):
            refs[t >= t_step2, 0] = sp_low

    return P_solar, P_load, refs


def _determine_operating_mode(u_p: float, a_t: float, h_u: float, P_solar: float, P_load: float, p: Params) -> str:
    """Classify the instantaneous operating state of the PHES system."""
    if u_p > 0.02 and a_t <= 0.02:
        return "PUMPING / CHARGING"
    if a_t > 0.02 and u_p <= 0.02:
        return "GENERATING / DISCHARGING"
    if h_u <= p.hu_min + 0.02:
        return "LOW STORAGE"
    if P_solar < P_load:
        return "SOLAR DEFICIT"
    return "IDLE"


def simulate(config: dict, params: Params = None):
    """Deterministic fixed-step RK4 simulation of the PHES digital twin."""
    from core.analysis import (
        controllability_analysis,
        design_lqi,
        design_lqr,
        design_observer,
        design_pole_placement,
        linearize_plant,
        observability_analysis,
    )

    p = params or Params()
    dt = float(config.get("dt", 1.0))
    tf = float(config.get("duration", 600.0))
    n = int(round(tf / dt)) + 1
    t = np.linspace(0.0, tf, n)

    x = np.zeros((n, 3), dtype=float)
    u = np.zeros((n, 2), dtype=float)
    Q_p_log = np.zeros(n, dtype=float)
    Q_t_log = np.zeros(n, dtype=float)
    H_net_log = np.zeros(n, dtype=float)
    P_pump_log = np.zeros(n, dtype=float)
    P_gen_log = np.zeros(n, dtype=float)
    E_stored_log = np.zeros(n, dtype=float)
    modes_log = []

    y = np.zeros((n, 3), dtype=float)
    xhat = np.full((n, 3), np.nan, dtype=float)
    interlock = np.zeros(n, dtype=bool)

    x[0] = np.array(config.get("initial", [p.hu0, p.hl0, 0.0]), dtype=float)
    x[0, 0] = np.clip(x[0, 0], 0.0, p.Hu)
    x[0, 1] = np.clip(x[0, 1], 0.0, p.Hl)
    x[0, 2] = np.clip(x[0, 2], 0.0, p.omega_max)

    P_solar, P_load, refs = _build_profiles(t, config, p)

    ctrl_mode = config.get("mode", "LQR")
    u_manual = np.array(config.get("manual", [0.0, 0.0]), dtype=float)
    kp = float(config.get("kp_hu", 4.5))
    ki = float(config.get("ki_hu", 0.02))
    kd = float(config.get("kd_hu", 0.5))

    fault_time = float(config.get("fault_time", tf + 1.0))
    fault_sensor = int(config.get("fault_sensor", 0))
    fault_type = config.get("fault_type", "Dropout")
    fault_bias = float(config.get("fault_bias", 0.15 if fault_sensor < 2 else 8.0))
    noise_std = np.array(config.get("noise_std", [0.0, 0.0, 0.0]), dtype=float)
    rng = np.random.default_rng(int(config.get("seed", 2026)))
    use_obs_fb = bool(config.get("use_observer_feedback", False))

    # Linearize around a generating operating point so turbine-generator coupling is active
    x_nom = np.array([p.hu0, p.hl0, p.omega0], dtype=float)
    u_nom = np.array([0.0, p.at0], dtype=float)
    d_nom = np.array([p.P_solar0, p.P_load0], dtype=float)
    lin = linearize_plant(x_nom, u_nom, d_nom, p)
    A, B, E = lin["A"], lin["B"], lin["E"]
    x0_lin, u0_lin, d0_lin = lin["x0"], lin["u0"], lin["d0"]

    # Controllable 2-state subsystem [h_u, omega] (since A_u*h_u + A_l*h_l = const)
    A_sub = lin["A_sub"]
    B_sub = lin["B_sub"]
    ctrb_full = controllability_analysis(A, B)
    ctrb_sub = controllability_analysis(A_sub, B_sub)
    obsv_nominal = observability_analysis(A, (True, True, True))

    K_mimo = None
    Ki_lqi = 0.0
    cl_eigs = None
    if ctrl_mode == "LQR":
        Q_w = np.diag(config.get("lqr_q", [250.0, 0.05]))
        R_w = np.diag(config.get("lqr_r", [1.0, 1.0]))
        lqr_res = design_lqr(A_sub, B_sub, Q_w, R_w)
        K_mimo = lqr_res["K"]
        cl_eigs = lqr_res["cl_eigenvalues"]
    elif ctrl_mode == "LQI":
        Q_w = np.diag(config.get("lqr_q", [250.0, 0.05]))
        Q_i = float(config.get("lqi_qi", 8.0))
        R_w = np.diag(config.get("lqr_r", [1.0, 1.0]))
        lqi_res = design_lqi(A_sub, B_sub, Q_w, Q_i, R_w)
        K_mimo = lqi_res["Kx"]
        Ki_lqi = lqi_res["Ki"]
        cl_eigs = lqi_res["cl_eigenvalues"]
    elif ctrl_mode == "Pole Placement":
        desired_poles = config.get("pp_poles", (-0.08, -0.55))
        pp_res = design_pole_placement(A_sub, B_sub, desired_poles)
        K_mimo = pp_res["K"]
        cl_eigs = pp_res["cl_eigenvalues"]

    xhat[0] = x[0].copy()
    observer_gain_cache = {}
    obsv_active = obsv_nominal
    integ_hu = 0.0
    prev_e_hu = 0.0

    for k in range(n - 1):
        tk = t[k]
        xx = x[k]
        ps_k = float(P_solar[k])
        pl_k = float(P_load[k])
        dk = np.array([ps_k, pl_k], dtype=float)

        # Sensor measurement (with optional fault & noise)
        y[k] = xx + rng.normal(0.0, noise_std, 3)
        ydev = y[k] - x0_lin
        if tk >= fault_time:
            if fault_type == "Dropout":
                ydev[fault_sensor] = np.nan
            elif fault_type == "Bias":
                ydev[fault_sensor] += fault_bias
        available = np.isfinite(ydev)
        y[k] = x0_lin + ydev

        # Feedback state: true/measured or observer estimate
        if use_obs_fb and np.all(np.isfinite(xhat[k])):
            x_fb = xhat[k]
        else:
            x_fb = np.where(available, y[k], xhat[k])

        h_u_fb, h_l_fb, omega_fb = x_fb
        e_hu = refs[k, 0] - h_u_fb
        surplus = ps_k - pl_k  # >0 means solar surplus; <0 means solar deficit

        # Energy-aware supervisory + feedback control law
        if ctrl_mode == "Manual":
            u_p, a_t = float(u_manual[0]), float(u_manual[1])
        elif ctrl_mode == "Open-Loop":
            # Pure solar/load rule without closed-loop level feedback
            if surplus > 20.0:
                u_p = min(1.0, surplus / 900.0)
                a_t = 0.0
            elif surplus < -20.0:
                u_p = 0.0
                a_t = min(1.0, abs(surplus) / 550.0)
            else:
                u_p, a_t = 0.0, 0.0
        else:
            # Closed-loop feedback (PID, LQR, LQI, Pole Placement)
            # Determine desired power balance & level tracking action
            if ctrl_mode == "PID":
                deriv_hu = (e_hu - prev_e_hu) / dt if k > 0 else 0.0
                prev_e_hu = e_hu
                cmd_raw = kp * e_hu + ki * integ_hu + kd * deriv_hu
                # Anti-windup: only integrate if not saturated in the same direction
                if (-1.0 < cmd_raw < 1.0) or (cmd_raw >= 1.0 and e_hu < 0) or (cmd_raw <= -1.0 and e_hu > 0):
                    integ_hu = float(np.clip(integ_hu + e_hu * dt, -30.0, 30.0))
            else:
                # Modern MIMO state feedback on [h_u, omega]
                x_sub = np.array([h_u_fb, omega_fb], dtype=float)
                r_sub = np.array([refs[k, 0], refs[k, 2]], dtype=float)
                u_fb = -K_mimo @ (x_sub - r_sub)
                if ctrl_mode == "LQI":
                    u_fb = u_fb + Ki_lqi * integ_hu
                    if abs(u_fb[0]) < 1.0 and abs(u_fb[1]) < 1.0:
                        integ_hu = float(np.clip(integ_hu + e_hu * dt, -30.0, 30.0))
                # Combine net level drive (positive => pump, negative => generate)
                cmd_raw = float(u_fb[0] - 0.35 * u_fb[1])

            # Coordinate with solar availability and load deficit
            if config.get("experiment") == "Setpoint Tracking":
                # Pure level/energy setpoint tracking mode
                if cmd_raw >= 0.01:
                    u_p = float(np.clip(cmd_raw, 0.0, 1.0))
                    a_t = 0.0
                elif cmd_raw <= -0.01:
                    u_p = 0.0
                    a_t = float(np.clip(-cmd_raw, 0.0, 1.0))
                else:
                    u_p, a_t = 0.0, 0.0
            else:
                # Hybrid renewable energy management + level regulation
                if surplus > 20.0 and h_u_fb < p.Hu - 0.05:
                    # Solar surplus available: pump proportional to surplus & level demand
                    p_cap = min(1.0, surplus / 900.0)
                    u_p = float(np.clip(max(0.0, cmd_raw) if e_hu > 0.02 else p_cap * np.clip(0.5 + 0.5 * cmd_raw, 0.0, 1.0), 0.0, p_cap))
                    a_t = 0.0
                elif surplus < -20.0 and h_u_fb > p.hu_min + 0.02:
                    # Solar deficit: discharge through turbine to support load
                    p_req = min(1.0, abs(surplus) / 520.0)
                    u_p = 0.0
                    a_t = float(np.clip(max(p_req, -cmd_raw * 0.4), 0.0, 1.0))
                elif e_hu < -0.04 and h_u_fb > p.hu_min + 0.02:
                    u_p = 0.0
                    a_t = float(np.clip(-cmd_raw, 0.0, 1.0))
                elif e_hu > 0.04 and surplus > 0.0:
                    u_p = float(np.clip(cmd_raw, 0.0, min(1.0, ps_k / 900.0)))
                    a_t = 0.0
                else:
                    u_p, a_t = 0.0, 0.0

        # Physical safety interlocks: prevent overfill, dry-run, and unobservable over-pumping
        trip = False
        if xx[0] >= p.Hu - 1e-4 and u_p > 0.0:
            u_p = 0.0
            trip = True
        if xx[1] <= p.hl_min + 1e-4 and u_p > 0.0:
            u_p = 0.0
            trip = True
        if xx[0] <= p.hu_min + 1e-4 and a_t > 0.0:
            a_t = 0.0
            trip = True
        if not obsv_active["is_observable"] and not obsv_active["observable_states"][0] and use_obs_fb:
            # Safe response if upper reservoir level is unobservable
            u_p = 0.0
            trip = True

        # Mutual exclusion: never pump and generate simultaneously
        if u_p > 0.0 and a_t > 0.0:
            if u_p >= a_t:
                a_t = 0.0
            else:
                u_p = 0.0

        uk = np.array([np.clip(u_p, 0.0, 1.0), np.clip(a_t, 0.0, 1.0)], dtype=float)
        u[k] = uk
        interlock[k] = trip

        fp = flows_and_powers(xx, uk, p)
        Q_p_log[k] = fp["Q_p"]
        Q_t_log[k] = fp["Q_t"]
        H_net_log[k] = fp["H_net"]
        P_pump_log[k] = fp["P_pump"]
        P_gen_log[k] = fp["P_gen"]
        E_stored_log[k] = stored_energy_Wh(xx[0], xx[1], p)
        modes_log.append(_determine_operating_mode(uk[0], uk[1], xx[0], ps_k, pl_k, p))

        x[k + 1] = rk4_step(tk, xx, uk, dk, p, dt)

        # Luenberger observer update
        if ctrl_mode not in ("Manual", "Open-Loop"):
            key = tuple(available.tolist())
            if key not in observer_gain_cache:
                obs_check = observability_analysis(A, available)
                Lm = design_observer(A, available, poles=(-0.12, -0.15, -0.60))
                observer_gain_cache[key] = (obs_check, Lm)
            obs_check, Lm = observer_gain_cache[key]
            obsv_active = obs_check
            if Lm is not None:
                Cm = obs_check["C"]
                innovation = Cm @ (np.nan_to_num(ydev) - np.nan_to_num(xhat[k] - x0_lin))
                xhat[k + 1] = xhat[k] + dt * (
                    A @ (xhat[k] - x0_lin) + B @ (uk - u0_lin) + E @ (dk - d0_lin) + Lm @ innovation
                )
                xhat[k + 1, 0] = np.clip(xhat[k + 1, 0], 0.0, p.Hu)
                xhat[k + 1, 1] = np.clip(xhat[k + 1, 1], 0.0, p.Hl)
                xhat[k + 1, 2] = np.clip(xhat[k + 1, 2], 0.0, p.omega_max)
            else:
                xhat[k + 1] = xhat[k]
        else:
            xhat[k + 1] = x[k + 1]

    # Final sample
    u[-1] = u[-2] if n > 1 else u_manual
    fp_last = flows_and_powers(x[-1], u[-1], p)
    Q_p_log[-1] = fp_last["Q_p"]
    Q_t_log[-1] = fp_last["Q_t"]
    H_net_log[-1] = fp_last["H_net"]
    P_pump_log[-1] = fp_last["P_pump"]
    P_gen_log[-1] = fp_last["P_gen"]
    E_stored_log[-1] = stored_energy_Wh(x[-1, 0], x[-1, 1], p)
    modes_log.append(_determine_operating_mode(u[-1, 0], u[-1, 1], x[-1, 0], P_solar[-1], P_load[-1], p))
    y[-1] = x[-1] + rng.normal(0.0, noise_std, 3)
    if np.isnan(xhat).any():
        xhat[-1] = x[-1]

    # Energy accounting (Wh)
    E_solar_Wh = float(trapezoid(P_solar, t) / 3600.0)
    E_load_Wh = float(trapezoid(P_load, t) / 3600.0)
    E_pump_Wh = float(trapezoid(P_pump_log, t) / 3600.0)
    E_gen_Wh = float(trapezoid(P_gen_log, t) / 3600.0)
    # Account for any net drawdown of pre-existing stored energy so open-window
    # discharge never falsely reports >100% round-trip efficiency.
    E_drawdown_Wh = max(0.0, float(E_stored_log[0] - E_stored_log[-1]))
    E_in_equiv_Wh = E_pump_Wh + (E_drawdown_Wh / p.eta_p)
    eta_rt = (E_gen_Wh / E_in_equiv_Wh * 100.0) if (E_pump_Wh > 1e-6 and E_in_equiv_Wh > 1e-6) else 0.0

    # Tracking & control metrics
    e = refs - x
    ise = trapezoid(e ** 2, t, axis=0)
    sat_mask = (u >= 1.0 - 1e-6)
    tol_band = np.maximum(0.02 * np.abs(refs[-1]), [0.02, 0.02, 1.0])
    settling_times = []
    for j in range(3):
        out = np.where(np.abs(e[:, j]) > tol_band[j])[0]
        settling_times.append(float(t[out[-1]]) if len(out) else 0.0)

    # Stored energy reference trajectory (corresponding to refs[:, 0])
    E_stored_ref = np.array([stored_energy_Wh(refs[i, 0], x[i, 1], p) for i in range(n)], dtype=float)

    return {
        "t": t,
        "x": x,
        "u": u,
        "Q_p": Q_p_log,
        "Q_t": Q_t_log,
        "H_net": H_net_log,
        "P_solar": P_solar,
        "P_load": P_load,
        "P_pump": P_pump_log,
        "P_gen": P_gen_log,
        "E_stored": E_stored_log,
        "E_stored_ref": E_stored_ref,
        "modes": modes_log,
        "y": y,
        "xhat": xhat,
        "ref": refs,
        "error": e,
        "interlock": interlock,
        "saturated": sat_mask,
        "ise": ise,
        "final_error": e[-1],
        "settling_time": settling_times,
        "max_level": np.max(x[:, :2], axis=0),
        "min_level": np.min(x[:, :2], axis=0),
        "E_solar_Wh": E_solar_Wh,
        "E_load_Wh": E_load_Wh,
        "E_pump_Wh": E_pump_Wh,
        "E_gen_Wh": E_gen_Wh,
        "eta_rt_pct": float(eta_rt),
        "P_gen_max": float(np.max(P_gen_log)),
        "P_pump_max": float(np.max(P_pump_log)),
        "saturation_pct": float(np.mean(sat_mask) * 100.0),
        "interlock_pct": float(np.mean(interlock) * 100.0),
        "linear_model": lin,
        "ctrb_info": ctrb_sub,
        "ctrb_full": ctrb_full,
        "obsv_info": obsv_active,
        "cl_eigenvalues": cl_eigs,
        "K_mimo": K_mimo,
        "Ki_lqi": Ki_lqi,
        "params": asdict(p),
    }
