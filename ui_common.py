from pathlib import Path
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.io import loadmat
from core.plant import Params, simulate
from core.theme import get_theme

ROOT = Path(__file__).resolve().parent
MAT_PATH = ROOT / 'data' / 'stage10_integrated_results.mat'


@st.cache_resource
def load_matlab_reference():
    if not MAT_PATH.exists():
        return None
    raw = loadmat(MAT_PATH, simplify_cells=True)
    ss = raw.get('ss', {})
    ob = raw.get('observers', {})
    if not isinstance(ss, dict) or not isinstance(ob, dict):
        return None
    return {k: np.asarray(ss[k], dtype=float) for k in ['A', 'B', 'E', 'C', 'x0', 'u0']} | {
        'd0': float(ss['d0']),
        'L': np.asarray(ob['L'], dtype=float),
        'Kpp': np.asarray(raw.get('Kpp'), dtype=float),
        'Klqr': np.asarray(raw.get('Klqr'), dtype=float),
        'Kx': np.asarray(raw.get('Kx'), dtype=float),
        'Ki': np.asarray(raw.get('Ki'), dtype=float).reshape(-1),
    }


def defaults():
    p = Params()
    return {
        'mode': 'PID',
        'experiment': 'Normal operation',
        'duration': 900.0,
        'dt': 0.5,
        'initial': [0.20, 0.20, 40.0],
        'setpoints': [0.20, 0.20, 40.0],
        'manual': [p.u10, p.u20, p.valve0, p.heater0],
        'kp': [18.0, 24.0, 5.0],
        'ki': [0.015, 0.025, 0.15],
        'kd': [0.0, 0.0, 0.0],
        'valve_command': p.valve0,
        'valve_auto': False,
        'qd_before': p.qd0,
        'qd_after': p.qd0,
        'demand_step_time': 3601.0,
        'setpoint_step_time': 300.0,
        'setpoint_step_state': 1,
        'step_value': 0.22,
        'fault_time': 300.0,
        'fault_sensor': 1,
        'fault_type': 'Dropout',
        'fault_bias': 0.02,
        'noise_std': [0.0002, 0.0002, 0.05],
        'seed': 2026,
        'use_observer_feedback': False,
    }


def run_and_store(cfg, silent=False):
    plant_params = Params(**cfg.get('plant_params', {}))
    res = simulate(cfg, plant_params, load_matlab_reference())
    st.session_state['simulation'] = res
    st.session_state['simulation_config'] = cfg.copy()
    if not silent:
        st.toast('Simulation updated', icon='✅')
    return res


def ensure_simulation():
    if 'simulation' not in st.session_state:
        cfg = defaults()
        cfg['experiment'] = 'Setpoint step'
        cfg['setpoint_step_time'] = 180.0
        cfg['setpoint_step_state'] = 1
        cfg['step_value'] = 0.24
        run_and_store(cfg, silent=True)
    return st.session_state['simulation'], st.session_state.get('simulation_config', defaults())


def show_annunciator(r, theme=None):
    t = theme or get_theme()
    ctrb = r['ctrb_info']
    obsv = r['obsv_info']
    il_pct = r['interlock_pct']
    sat_pct = r['saturation_pct']
    badges = [
        f"<span class='scada-badge {'badge-ok' if ctrb['is_controllable'] else 'badge-err'}'>Controllability: {ctrb['rank']}/{ctrb['n']}</span>",
        f"<span class='scada-badge {'badge-ok' if obsv['is_observable'] else 'badge-err'}'>Observability: {obsv['rank']}/{obsv['n']}</span>",
        f"<span class='scada-badge {'badge-ok' if il_pct == 0 else 'badge-err'}'>Heater Interlock Trips: {il_pct:.1f}%</span>",
        f"<span class='scada-badge {'badge-ok' if sat_pct < 5 else 'badge-warn'}'>Actuator Saturation: {sat_pct:.1f}%</span>",
    ]
    st.markdown("".join(badges), unsafe_allow_html=True)


def show_metrics(r, theme=None):
    c = st.columns(4)
    c[0].metric('Final Tank 1 (h1)', f"{r['x'][-1,0]:.3f} m", delta=f"{r['x'][-1,0]-r['ref'][-1,0]:+.4f} m")
    c[1].metric('Final Tank 2 (h2)', f"{r['x'][-1,1]:.3f} m", delta=f"{r['x'][-1,1]-r['ref'][-1,1]:+.4f} m")
    c[2].metric('Final Temp (T2)', f"{r['x'][-1,2]:.2f} °C", delta=f"{r['x'][-1,2]-r['ref'][-1,2]:+.2f} °C")
    c[3].metric('Heater Energy', f"{r['energy_Wh']:.2f} Wh")
    c2 = st.columns(4)
    c2[0].metric('ISE (h1 / h2 / T2)', f"{r['ise'][0]:.3g} / {r['ise'][1]:.3g} / {r['ise'][2]:.3g}")
    c2[1].metric('Settling Time (h1/h2/T2)', f"{r['settling_time'][0]:.0f}s / {r['settling_time'][1]:.0f}s / {r['settling_time'][2]:.0f}s")
    c2[2].metric('Max Level (T1 / T2)', f"{r['max_level'][0]:.3f} / {r['max_level'][1]:.3f} m")
    c2[3].metric('Actuator Saturation', f"{r['saturation_pct']:.1f}%")


def _apply_plotly_theme(fig, theme):
    fig.update_layout(
        template=theme['plotly_template'],
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor=theme['plot_bg'],
        font=dict(color=theme['text']),
        hovermode='x unified',
    )
    fig.update_xaxes(gridcolor=theme['grid'], zerolinecolor=theme['border'])
    fig.update_yaxes(gridcolor=theme['grid'], zerolinecolor=theme['border'])
    return fig


def trends_figure(r, theme=None):
    theme = theme or get_theme()
    t = r['t']
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.07,
        subplot_titles=('Tank Levels (m)', 'Tank 2 Temperature (°C)', 'Actuator Commands & Heater Power'),
    )
    fig.add_trace(go.Scatter(x=t, y=r['x'][:, 0], name='Tank 1 (h1)', line=dict(color=theme['accent'], width=2.2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=r['ref'][:, 0], name='h1 Setpoint', line=dict(color=theme['accent'], dash='dash', width=1.4)), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=r['x'][:, 1], name='Tank 2 (h2)', line=dict(color=theme['accent_2'], width=2.2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=r['ref'][:, 1], name='h2 Setpoint', line=dict(color=theme['accent_2'], dash='dash', width=1.4)), row=1, col=1)

    fig.add_trace(go.Scatter(x=t, y=r['x'][:, 2], name='T2 Actual', line=dict(color=theme['warning'], width=2.4)), row=2, col=1)
    fig.add_trace(go.Scatter(x=t, y=r['ref'][:, 2], name='T2 Setpoint', line=dict(color=theme['danger'], dash='dash', width=1.5)), row=2, col=1)

    for j, (name, col) in enumerate([
        ('Pump 1 (u1)', theme['accent']),
        ('Pump 2 (u2)', theme['accent_2']),
        ('Outlet Valve (a)', '#a78bfa'),
        ('Heater (W)', theme['warning']),
    ]):
        fig.add_trace(go.Scatter(x=t, y=r['u'][:, j], name=name, line=dict(color=col, width=1.8)), row=3, col=1)

    fig.update_yaxes(title_text='m', row=1, col=1)
    fig.update_yaxes(title_text='°C', row=2, col=1)
    fig.update_yaxes(title_text='Cmd / W', row=3, col=1)
    fig.update_xaxes(title_text='Time (s)', row=3, col=1)
    fig.update_layout(height=740, legend=dict(orientation='h', y=-0.10))
    return _apply_plotly_theme(fig, theme)


def observer_figure(r, theme=None):
    theme = theme or get_theme()
    t = r['t']
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.07,
        subplot_titles=(
            'Tank 1 Level — Actual vs. Observer Estimate vs. Sensor',
            'Tank 2 Level — Actual vs. Observer Estimate vs. Sensor',
            'Tank 2 Temperature — Actual vs. Observer Estimate vs. Sensor',
        ),
    )
    labels = ['Tank 1', 'Tank 2', 'Temperature']
    units = ['m', 'm', '°C']
    for j in range(3):
        fig.add_trace(go.Scatter(x=t, y=r['x'][:, j], name=f'{labels[j]} Actual', line=dict(color=theme['accent'], width=2)), row=j + 1, col=1)
        fig.add_trace(go.Scatter(x=t, y=r['xhat'][:, j], name=f'{labels[j]} Observer', line=dict(color=theme['accent_2'], dash='dash', width=2)), row=j + 1, col=1)
        fig.add_trace(go.Scatter(x=t, y=r['y'][:, j], name=f'{labels[j]} Sensor', mode='markers', marker=dict(size=2.5, color=theme['warning'], opacity=0.6)), row=j + 1, col=1)
        fig.update_yaxes(title_text=units[j], row=j + 1, col=1)
    fig.update_xaxes(title_text='Time (s)', row=3, col=1)
    fig.update_layout(height=740, legend=dict(orientation='h', y=-0.10))
    return _apply_plotly_theme(fig, theme)


def pole_zero_figure(A, cl_eigs=None, theme=None):
    theme = theme or get_theme()
    ol_eigs = np.linalg.eigvals(A)
    fig = go.Figure()
    fig.add_vline(x=0, line_dash='dash', line_color=theme['danger'], opacity=0.7)
    fig.add_hline(y=0, line_dash='dot', line_color=theme['border'])
    fig.add_trace(
        go.Scatter(
            x=np.real(ol_eigs),
            y=np.imag(ol_eigs),
            mode='markers',
            name='Open-Loop Poles',
            marker=dict(symbol='x', size=12, color=theme['warning'], line=dict(width=2)),
        )
    )
    if cl_eigs is not None:
        fig.add_trace(
            go.Scatter(
                x=np.real(cl_eigs),
                y=np.imag(cl_eigs),
                mode='markers',
                name='Closed-Loop Poles',
                marker=dict(symbol='circle', size=11, color=theme['accent_2']),
            )
        )
    fig.update_layout(
        title='s-Plane Pole Map (Stability: Re(λ) < 0)',
        xaxis_title='Real Axis σ (1/s)',
        yaxis_title='Imaginary Axis jω (rad/s)',
        height=320,
        margin=dict(l=20, r=20, t=42, b=20),
    )
    return _apply_plotly_theme(fig, theme)


def download_results(r):
    import pandas as pd
    df = pd.DataFrame(
        {
            'time_s': r['t'],
            'h1_m': r['x'][:, 0],
            'h2_m': r['x'][:, 1],
            'T2_C': r['x'][:, 2],
            'h1_ref_m': r['ref'][:, 0],
            'h2_ref_m': r['ref'][:, 1],
            'T2_ref_C': r['ref'][:, 2],
            'pump1': r['u'][:, 0],
            'pump2': r['u'][:, 1],
            'valve': r['u'][:, 2],
            'heater_W': r['u'][:, 3],
            'q1_m3_s': r['flows'][:, 0],
            'q12_m3_s': r['flows'][:, 1],
            'q_valve_m3_s': r['flows'][:, 2],
            'demand_m3_s': r['qd'],
        }
    )
    st.download_button('Download simulation CSV', df.to_csv(index=False).encode(), file_name='stage11_simulation.csv', mime='text/csv')
