import streamlit as st
from core.plant import Params
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    defaults,
    ensure_simulation,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(
    page_title='Thermal-Hydraulic Digital Twin | Industrial Case Study',
    page_icon='🏭',
    layout='wide',
)

theme = render_theme_toggle()

st.markdown(
    """
    <div class="scada-banner">
      <div style="font-size:0.78rem;letter-spacing:0.06em;text-transform:uppercase;opacity:0.75;">
        Industrial Case Study • Process Control &amp; Digital Twin HMI
      </div>
      <h2 style="margin:2px 0 4px 0;">Two-Tank Thermal-Hydraulic Buffer &amp; Blending Skid</h2>
      <div style="font-size:0.9rem;opacity:0.85;">
        Real-time nonlinear plant simulation • Dynamic Jacobian linearization • Controllability, Observability &amp; Luenberger Virtual Sensing
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header('Plant & Controller Setup')
    cfg = defaults()

    preset = st.selectbox(
        'Industrial Scenario Preset',
        [
            'Setpoint Step (Level & Temp)',
            'Nominal Steady Operation',
            'Consumer Demand Surge',
            'Sensor Dropout (Virtual Sensing)',
            'Low-Level Heater Interlock',
        ],
    )

    st.subheader('Control Strategy')
    cfg['mode'] = st.selectbox('Controller Mode', ['PID', 'LQR', 'LQI', 'Pole Placement', 'Manual'], index=0)
    cfg['duration'] = st.slider('Duration (s)', 180, 1800, 600, 60)
    cfg['dt'] = st.select_slider('Integration Step dt (s)', options=[0.2, 0.5, 1.0], value=0.5)
    animation_speed = st.select_slider('P&ID Playback Speed', options=[0.5, 1.0, 2.0, 4.0], value=1.0)

    with st.expander('Physical Skid Parameters', expanded=False):
        A1 = st.number_input('Tank 1 Area A1 (m²)', 0.004, 0.05, 0.010, 0.001, format='%.3f')
        A2 = st.number_input('Tank 2 Area A2 (m²)', 0.004, 0.05, 0.010, 0.001, format='%.3f')
        H1 = st.number_input('Tank 1 Max Height H1 (m)', 0.15, 0.80, 0.40, 0.01)
        H2 = st.number_input('Tank 2 Max Height H2 (m)', 0.15, 0.80, 0.40, 0.01)
        q1mult = st.slider('Pump 1 Capacity Multiplier', 0.5, 1.5, 1.0, 0.05)
        q2mult = st.slider('Pump 2 Capacity Multiplier', 0.5, 1.5, 1.0, 0.05)
        UA = st.number_input('Heat Loss UA (W/K)', 0.0, 3.0, 0.50, 0.05)
        Tin = st.number_input('Inlet Water Temp Tin (°C)', 5.0, 80.0, 35.0, 1.0)
        Tamb = st.number_input('Ambient Temp Tamb (°C)', -5.0, 50.0, 22.0, 1.0)
        cfg['plant_params'] = {
            'A1': A1, 'A2': A2, 'H1': H1, 'H2': H2,
            'q1max': Params().q1max * q1mult, 'q12max': Params().q12max * q2mult,
            'UA': UA, 'Tin': Tin, 'Tamb': Tamb,
        }

    with st.expander('Initial State & Setpoints', expanded=True):
        H1_cur = cfg.get('plant_params', {}).get('H1', 0.40)
        H2_cur = cfg.get('plant_params', {}).get('H2', 0.40)
        cfg['initial'] = [
            st.slider('Initial h1 (m)', 0.02, float(H1_cur), min(0.20, float(H1_cur)), 0.01),
            st.slider('Initial h2 (m)', 0.02, float(H2_cur), min(0.20, float(H2_cur)), 0.01),
            st.slider('Initial T2 (°C)', 10.0, 80.0, 40.0, 0.5),
        ]
        cfg['setpoints'] = [
            st.slider('Setpoint h1 (m)', 0.05, float(H1_cur), min(0.22, float(H1_cur)), 0.005),
            st.slider('Setpoint h2 (m)', 0.05, float(H2_cur), min(0.24, float(H2_cur)), 0.005),
            st.slider('Setpoint T2 (°C)', 15.0, 80.0, 43.0, 0.5),
        ]

    with st.expander('Actuators & PID Gains', expanded=False):
        cfg['manual'] = [
            st.slider('Manual Pump 1 (u1)', 0.0, 1.0, 0.50, 0.01),
            st.slider('Manual Pump 2 (u2)', 0.0, 1.0, 0.50, 0.01),
            st.slider('Outlet Valve Opening (a)', 0.0, 1.0, 0.25, 0.01),
            st.slider('Manual Heater Power (W)', 0.0, 100.0, float(Params().heater0), 1.0),
        ]
        cfg['valve_command'] = cfg['manual'][2]
        cfg['valve_auto'] = st.checkbox('Enable Auto Valve Trim', False)
        cfg['kp'] = [
            st.number_input('Kp h1', 0.0, 200.0, 18.0),
            st.number_input('Kp h2', 0.0, 200.0, 24.0),
            st.number_input('Kp T2', 0.0, 50.0, 5.0),
        ]
        cfg['ki'] = [
            st.number_input('Ki h1', 0.0, 2.0, 0.015, format='%.4f'),
            st.number_input('Ki h2', 0.0, 2.0, 0.025, format='%.4f'),
            st.number_input('Ki T2', 0.0, 5.0, 0.15, format='%.3f'),
        ]

    # Apply preset overrides cleanly
    if preset == 'Nominal Steady Operation':
        cfg['experiment'] = 'Normal operation'
        cfg['setpoints'] = list(cfg['initial'])
    elif preset == 'Setpoint Step (Level & Temp)':
        cfg['experiment'] = 'Setpoint step'
        cfg['setpoint_step_time'] = min(180.0, cfg['duration'] * 0.3)
        cfg['setpoint_step_state'] = 1
        cfg['step_value'] = cfg['setpoints'][1]
    elif preset == 'Consumer Demand Surge':
        cfg['experiment'] = 'Demand step'
        cfg['demand_step_time'] = min(180.0, cfg['duration'] * 0.3)
        cfg['qd_before'] = Params().qd0
        cfg['qd_after'] = Params().demandAfter
    elif preset == 'Sensor Dropout (Virtual Sensing)':
        cfg['experiment'] = 'Sensor failure and virtual sensing'
        cfg['fault_time'] = min(180.0, cfg['duration'] * 0.3)
        cfg['fault_sensor'] = 1
        cfg['fault_type'] = 'Dropout'
        cfg['use_observer_feedback'] = True
    elif preset == 'Low-Level Heater Interlock':
        cfg['experiment'] = 'Normal operation'
        cfg['mode'] = 'Manual'
        cfg['initial'] = [0.15, 0.04, 40.0]
        cfg['manual'] = [0.20, 0.10, 0.80, 90.0]

    reset = st.button('↺ Reset to Defaults', use_container_width=True)
    if reset:
        st.session_state.pop('simulation', None)
        st.session_state.pop('simulation_config', None)
        st.rerun()

# Live-reactive simulation: automatically recomputes whenever any sidebar control changes
r = run_and_store(cfg, silent=True)
ensure_simulation()

show_annunciator(r, theme)

st.subheader('Live Process & Instrumentation Diagram (P&ID)')
render_animated_pid(r, theme, speed=animation_speed, height=515)

st.subheader('Active Control Loop Block Diagram')
render_block_diagram('controller', r, theme, mode=cfg['mode'], height=315)

st.subheader('Dynamic Performance KPIs')
show_metrics(r, theme)

st.subheader('State & Actuator Trends')
st.plotly_chart(trends_figure(r, theme), use_container_width=True)
