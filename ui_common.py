import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from core.plant import Params, simulate
from core.theme import get_theme


def defaults():
    p = Params()
    return {
        "mode": "LQR",
        "experiment": "Normal Solar-to-Hydro Cycle",
        "duration": 600.0,
        "dt": 1.0,
        "initial": [1.00, 1.00, 0.0],
        "setpoints": [1.35, 0.65, 55.0],
        "manual": [0.0, 0.0],
        "kp_hu": 4.5,
        "ki_hu": 0.02,
        "kd_hu": 0.5,
        "P_solar": 950.0,
        "P_load": 400.0,
        "solar_high": 1100.0,
        "solar_low": 100.0,
        "switch_time": 300.0,
        "hu_charge_sp": 1.35,
        "hu_discharge_sp": 0.70,
        "fault_time": 601.0,
        "fault_sensor": 0,
        "fault_type": "Dropout",
        "fault_bias": 0.15,
        "noise_std": [0.002, 0.002, 0.15],
        "seed": 2026,
        "use_observer_feedback": False,
    }


def run_and_store(cfg, silent=False):
    plant_params = Params(**cfg.get("plant_params", {}))
    res = simulate(cfg, plant_params)
    st.session_state["simulation"] = res
    st.session_state["simulation_config"] = cfg.copy()
    if not silent:
        st.toast("Simulation updated", icon="✅")
    return res


def ensure_simulation():
    if "simulation" not in st.session_state:
        cfg = defaults()
        run_and_store(cfg, silent=True)
    return st.session_state["simulation"], st.session_state.get("simulation_config", defaults())


def show_annunciator(r, theme=None):
    ctrb = r["ctrb_info"]
    obsv = r["obsv_info"]
    il_pct = r["interlock_pct"]
    sat_pct = r["saturation_pct"]
    mode_now = r["modes"][-1] if r.get("modes") else "IDLE"
    mode_cls = "badge-ok" if "GENERATING" in mode_now or "PUMPING" in mode_now else "badge-warn"
    badges = [
        f"<span class='scada-badge {mode_cls}'>Mode: {mode_now}</span>",
        f"<span class='scada-badge {'badge-ok' if ctrb['is_controllable'] else 'badge-err'}'>Subsystem Ctrb: {ctrb['rank']}/{ctrb['n']}</span>",
        f"<span class='scada-badge {'badge-ok' if obsv['is_observable'] else 'badge-err'}'>Observability: {obsv['rank']}/{obsv['n']}</span>",
        f"<span class='scada-badge {'badge-ok' if il_pct == 0 else 'badge-warn'}'>Safety Interlock: {il_pct:.1f}%</span>",
        f"<span class='scada-badge {'badge-ok' if sat_pct < 15 else 'badge-warn'}'>Actuator Sat: {sat_pct:.1f}%</span>",
    ]
    st.markdown("".join(badges), unsafe_allow_html=True)


def show_metrics(r, theme=None):
    c = st.columns(4)
    c[0].metric("Solar Power Available", f"{r['P_solar'][-1]:.0f} W", delta=f"Total {r['E_solar_Wh']:.1f} Wh")
    c[1].metric("Electrical Load Demand", f"{r['P_load'][-1]:.0f} W", delta=f"Total {r['E_load_Wh']:.1f} Wh")
    c[2].metric("Pumping Power", f"{r['P_pump'][-1]:.0f} W", delta=f"Consumed {r['E_pump_Wh']:.1f} Wh")
    c[3].metric("Generated Power", f"{r['P_gen'][-1]:.0f} W", delta=f"Recovered {r['E_gen_Wh']:.1f} Wh")

    c2 = st.columns(4)
    c2[0].metric("Upper Reservoir (h_u)", f"{r['x'][-1, 0]:.3f} m", delta=f"{r['x'][-1, 0] - r['ref'][-1, 0]:+.3f} m vs ref")
    c2[1].metric("Lower Reservoir (h_l)", f"{r['x'][-1, 1]:.3f} m")
    c2[2].metric("Stored Energy", f"{r['E_stored'][-1]:.1f} Wh", delta=f"{r['E_stored'][-1] - r['E_stored'][0]:+.1f} Wh net")
    c2[3].metric("Round-Trip Efficiency", f"{r['eta_rt_pct']:.1f}%")


def _apply_plotly_theme(fig, theme):
    fig.update_layout(
        template=theme["plotly_template"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme["plot_bg"],
        font=dict(color=theme["text"]),
        hovermode="x unified",
    )
    fig.update_xaxes(gridcolor=theme["grid"], zerolinecolor=theme["border"])
    fig.update_yaxes(gridcolor=theme["grid"], zerolinecolor=theme["border"])
    return fig


def trends_figure(r, theme=None):
    theme = theme or get_theme()
    t = r["t"]
    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=(
            "Reservoir Levels (m)",
            "Solar, Load, Pumping & Generated Power (W)",
            "Stored Gravitational Energy (Wh)",
            "Actuator Commands (Pump u_p & Turbine Gate a_t) & Speed (rad/s)",
        ),
    )
    fig.add_trace(go.Scatter(x=t, y=r["x"][:, 0], name="Upper Level h_u (m)", line=dict(color=theme["accent"], width=2.2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["ref"][:, 0], name="h_u Target (m)", line=dict(color=theme["warning"], dash="dash", width=1.6)), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["x"][:, 1], name="Lower Level h_l (m)", line=dict(color=theme["accent_2"], width=2.0)), row=1, col=1)

    fig.add_trace(go.Scatter(x=t, y=r["P_solar"], name="Solar Power (W)", line=dict(color=theme["warning"], width=2.0)), row=2, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["P_load"], name="Load Demand (W)", line=dict(color=theme["danger"], dash="dot", width=2.0)), row=2, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["P_pump"], name="Pump Power (W)", line=dict(color=theme["accent"], width=1.8)), row=2, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["P_gen"], name="Generated Power (W)", line=dict(color=theme["success"], width=2.2)), row=2, col=1)

    fig.add_trace(go.Scatter(x=t, y=r["E_stored"], name="Stored Energy (Wh)", line=dict(color=theme["accent"], width=2.2)), row=3, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["E_stored_ref"], name="Target Energy (Wh)", line=dict(color=theme["warning"], dash="dash", width=1.5)), row=3, col=1)

    fig.add_trace(go.Scatter(x=t, y=r["u"][:, 0], name="Pump Cmd u_p", line=dict(color=theme["accent"], width=1.8)), row=4, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["u"][:, 1], name="Turbine Gate a_t", line=dict(color=theme["success"], width=1.8)), row=4, col=1)
    fig.add_trace(go.Scatter(x=t, y=r["x"][:, 2] / 100.0, name="Speed ω/100 (rad/s)", line=dict(color=theme["text_muted"], dash="dot", width=1.5)), row=4, col=1)

    fig.update_yaxes(title_text="m", row=1, col=1)
    fig.update_yaxes(title_text="W", row=2, col=1)
    fig.update_yaxes(title_text="Wh", row=3, col=1)
    fig.update_yaxes(title_text="Norm", row=4, col=1)
    fig.update_xaxes(title_text="Time (s)", row=4, col=1)
    fig.update_layout(height=860, legend=dict(orientation="h", y=-0.08))
    return _apply_plotly_theme(fig, theme)


def observer_figure(r, theme=None):
    theme = theme or get_theme()
    t = r["t"]
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.07,
        subplot_titles=(
            "Upper Reservoir Level (h_u) — Actual vs. Observer vs. Sensor",
            "Lower Reservoir Level (h_l) — Actual vs. Observer vs. Sensor",
            "Turbine-Generator Speed (ω) — Actual vs. Observer vs. Sensor",
        ),
    )
    labels = ["Upper Level h_u", "Lower Level h_l", "Speed ω"]
    units = ["m", "m", "rad/s"]
    for j in range(3):
        fig.add_trace(go.Scatter(x=t, y=r["x"][:, j], name=f"{labels[j]} Actual", line=dict(color=theme["accent"], width=2)), row=j + 1, col=1)
        fig.add_trace(go.Scatter(x=t, y=r["xhat"][:, j], name=f"{labels[j]} Observer", line=dict(color=theme["accent_2"], dash="dash", width=2)), row=j + 1, col=1)
        fig.add_trace(go.Scatter(x=t, y=r["y"][:, j], name=f"{labels[j]} Sensor", mode="markers", marker=dict(size=2.8, color=theme["warning"], opacity=0.65)), row=j + 1, col=1)
        fig.update_yaxes(title_text=units[j], row=j + 1, col=1)
    fig.update_xaxes(title_text="Time (s)", row=3, col=1)
    fig.update_layout(height=740, legend=dict(orientation="h", y=-0.10))
    return _apply_plotly_theme(fig, theme)


def pole_zero_figure(A, cl_eigs=None, theme=None):
    theme = theme or get_theme()
    ol_eigs = np.linalg.eigvals(A)
    fig = go.Figure()
    fig.add_vline(x=0, line_dash="dash", line_color=theme["danger"], opacity=0.7)
    fig.add_hline(y=0, line_dash="dot", line_color=theme["border"])
    fig.add_trace(
        go.Scatter(
            x=np.real(ol_eigs),
            y=np.imag(ol_eigs),
            mode="markers",
            name="Open-Loop Poles",
            marker=dict(symbol="x", size=12, color=theme["warning"], line=dict(width=2)),
        )
    )
    if cl_eigs is not None:
        fig.add_trace(
            go.Scatter(
                x=np.real(cl_eigs),
                y=np.imag(cl_eigs),
                mode="markers",
                name="Closed-Loop Poles (Sub)",
                marker=dict(symbol="circle", size=11, color=theme["accent_2"]),
            )
        )
    fig.update_layout(
        title="s-Plane Pole Map (Stability: Re(λ) < 0)",
        xaxis_title="Real Axis σ (1/s)",
        yaxis_title="Imaginary Axis jω (rad/s)",
        height=320,
        margin=dict(l=20, r=20, t=42, b=20),
    )
    return _apply_plotly_theme(fig, theme)


def download_results(r):
    import pandas as pd
    df = pd.DataFrame(
        {
            "time_s": r["t"],
            "h_u_m": r["x"][:, 0],
            "h_l_m": r["x"][:, 1],
            "omega_rad_s": r["x"][:, 2],
            "h_u_ref_m": r["ref"][:, 0],
            "u_p_cmd": r["u"][:, 0],
            "a_t_gate": r["u"][:, 1],
            "Q_p_m3_s": r["Q_p"],
            "Q_t_m3_s": r["Q_t"],
            "P_solar_W": r["P_solar"],
            "P_load_W": r["P_load"],
            "P_pump_W": r["P_pump"],
            "P_gen_W": r["P_gen"],
            "E_stored_Wh": r["E_stored"],
            "mode": r["modes"],
        }
    )
    st.download_button(
        "Download PHES Simulation CSV",
        df.to_csv(index=False).encode(),
        file_name="solar_phes_simulation.csv",
        mime="text/csv",
    )
