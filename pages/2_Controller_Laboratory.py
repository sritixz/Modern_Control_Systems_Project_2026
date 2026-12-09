import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from core.plant import Params, simulate
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    _apply_plotly_theme,
    defaults,
    load_matlab_reference,
    pole_zero_figure,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(page_title='Controller Laboratory | Digital Twin', page_icon='🎛️', layout='wide')
theme = render_theme_toggle()

st.title('Controller Design & Benchmarking Laboratory')
st.caption('Live-reactive comparison of Classical 3-Loop PID vs. Modern MIMO State-Feedback (LQR, LQI, Pole Placement).')

base = defaults()
c_left, c_right = st.columns([1, 2.2])

with c_left:
    st.subheader('Controller & Scenario')
    mode = st.selectbox('Active Controller', ['LQR', 'LQI', 'Pole Placement', 'PID', 'Manual'])
    duration = st.slider('Simulation Duration (s)', 300, 1800, 720, 60)
    h1_sp = st.slider('Tank 1 Setpoint (m)', 0.05, 0.38, 0.22, 0.005)
    h2_sp = st.slider('Tank 2 Setpoint (m)', 0.05, 0.38, 0.24, 0.005)
    t2_sp = st.slider('Tank 2 Temp Setpoint (°C)', 20.0, 75.0, 43.0, 0.5)
    valve = st.slider('Outlet Valve Opening', 0.05, 1.0, 0.25, 0.01)
    auto_valve = st.checkbox('Enable Auto Valve Trim', False)
    demand_step = st.checkbox('Inject Consumer Demand Surge at t=240s', True)

    cfg = base | {
        'mode': mode,
        'duration': duration,
        'dt': 0.5,
        'setpoints': [h1_sp, h2_sp, t2_sp],
        'valve_command': valve,
        'valve_auto': auto_valve,
        'experiment': 'Demand step' if demand_step else 'Controller tuning',
        'demand_step_time': 240.0 if demand_step else duration + 1,
        'qd_after': Params().demandAfter if demand_step else Params().qd0,
    }

    if mode == 'PID':
        st.markdown('**PID Gains**')
        cfg['kp'] = [
            st.slider('Kp h1', 1.0, 80.0, 18.0, 1.0),
            st.slider('Kp h2', 1.0, 80.0, 24.0, 1.0),
            st.slider('Kp T2', 0.5, 25.0, 5.0, 0.5),
        ]
        cfg['ki'] = [
            st.slider('Ki h1', 0.0, 0.2, 0.015, 0.005),
            st.slider('Ki h2', 0.0, 0.2, 0.025, 0.005),
            st.slider('Ki T2', 0.0, 1.0, 0.15, 0.01),
        ]
    elif mode in ('LQR', 'LQI'):
        st.markdown('**LQR Cost Weights (Q, R)**')
        q1 = st.slider('Q(h1)', 50.0, 2500.0, 800.0, 50.0)
        q2 = st.slider('Q(h2)', 50.0, 2500.0, 1000.0, 50.0)
        q3 = st.slider('Q(T2)', 1.0, 60.0, 15.0, 1.0)
        cfg['lqr_q'] = [q1, q2, q3]
    elif mode == 'Pole Placement':
        st.markdown('**Desired Closed-Loop Poles**')
        p1 = st.slider('Pole 1 (1/s)', -0.15, -0.005, -0.035, 0.005)
        p2 = st.slider('Pole 2 (1/s)', -0.15, -0.005, -0.028, 0.005)
        p3 = st.slider('Pole 3 (1/s)', -0.15, -0.005, -0.018, 0.005)
        cfg['pp_poles'] = (p1, p2, p3)

    compare_pid = st.checkbox('Overlay Baseline PID Benchmark', value=True)

r = run_and_store(cfg, silent=True)

with c_right:
    show_annunciator(r, theme)
    render_block_diagram('controller', r, theme, mode=mode, height=305)
    show_metrics(r, theme)

st.subheader('Animated Skid Response')
render_animated_pid(r, theme, speed=1.5, height=510)

if compare_pid and mode != 'PID':
    st.subheader(f'Benchmark: {mode} vs. Baseline 3-Loop PID')
    r_pid = simulate(cfg | {'mode': 'PID'}, Params(), load_matlab_reference())
    comp_df = pd.DataFrame({
        'Metric': ['ISE (h1)', 'ISE (h2)', 'ISE (T2)', 'Energy (Wh)', 'Saturation (%)'],
        mode: [r['ise'][0], r['ise'][1], r['ise'][2], r['energy_Wh'], r['saturation_pct']],
        'Baseline PID': [r_pid['ise'][0], r_pid['ise'][1], r_pid['ise'][2], r_pid['energy_Wh'], r_pid['saturation_pct']],
    })
    st.dataframe(comp_df, hide_index=True, use_container_width=True)

    fig_cmp = go.Figure()
    fig_cmp.add_trace(go.Scatter(x=r['t'], y=r['x'][:, 1], name=f'{mode} h2 (m)', line=dict(color=theme['accent_2'], width=2.4)))
    fig_cmp.add_trace(go.Scatter(x=r_pid['t'], y=r_pid['x'][:, 1], name='PID h2 (m)', line=dict(color=theme['warning'], dash='dash', width=2.0)))
    fig_cmp.add_trace(go.Scatter(x=r['t'], y=r['ref'][:, 1], name='Setpoint h2', line=dict(color=theme['text_muted'], dash='dot')))
    fig_cmp.update_layout(title='Tank 2 Level Tracking Comparison', xaxis_title='Time (s)', yaxis_title='Level (m)', height=320)
    st.plotly_chart(_apply_plotly_theme(fig_cmp, theme), use_container_width=True)

c_p1, c_p2 = st.columns([1, 2])
with c_p1:
    st.plotly_chart(pole_zero_figure(r['linear_model']['A'], r.get('cl_eigenvalues'), theme), use_container_width=True)
with c_p2:
    st.plotly_chart(trends_figure(r, theme), use_container_width=True)
