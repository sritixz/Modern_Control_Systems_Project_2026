import streamlit as st
from core.plant import Params
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    defaults,
    observer_figure,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(page_title='Industrial Experiments | Digital Twin', page_icon='🧪', layout='wide')
theme = render_theme_toggle()

st.title('Guided Industrial Fault & Disturbance Experiments')
st.caption('Live-reactive experiments demonstrating disturbance rejection, setpoint tracking, and observer-based fault tolerance.')

choice = st.selectbox(
    'Select Industrial Case Experiment',
    [
        '1. Normal operation',
        '2. Sensor failure and virtual sensing',
        '3. Sudden consumer-demand increase',
        '4. Setpoint step and recovery',
    ],
)

cfg = defaults()
cfg['mode'] = st.radio('Controller', ['PID', 'LQR', 'LQI'], horizontal=True)
cfg['experiment'] = choice.split('. ', 1)[1]
cfg['dt'] = 0.5
sensor_mask = (True, True, True)

if choice.startswith('1'):
    st.markdown('**Industrial Question:** Does the skid hold target levels and temperature with minimal actuator wear?')
    c1, c2, c3, c4 = st.columns(4)
    cfg['duration'] = c1.slider('Duration (s)', 300, 1800, 600, 60, key='n_dur')
    cfg['setpoints'] = [
        c2.slider('Tank 1 Target (m)', 0.05, 0.38, 0.20, 0.005, key='n_h1'),
        c3.slider('Tank 2 Target (m)', 0.05, 0.38, 0.20, 0.005, key='n_h2'),
        c4.slider('Temp Target (°C)', 15.0, 75.0, 40.0, 0.5, key='n_t'),
    ]
elif choice.startswith('2'):
    st.markdown('**Industrial Question:** Can the Luenberger observer reconstruct a failed sensor from the remaining instruments and linearized model?')
    cfg['duration'] = 900.0
    c1, c2, c3, c4 = st.columns(4)
    cfg['fault_time'] = c1.slider('Fault Injection Time (s)', 60, 700, 240, 20)
    sensor = c2.selectbox('Failed Sensor', ['Tank 1 level (LT-101)', 'Tank 2 level (LT-102)', 'Tank 2 temperature (TT-102)'])
    idx = ['Tank 1 level (LT-101)', 'Tank 2 level (LT-102)', 'Tank 2 temperature (TT-102)'].index(sensor)
    cfg['fault_sensor'] = idx
    cfg['fault_type'] = c3.radio('Fault Mode', ['Dropout', 'Bias'], horizontal=True)
    cfg['fault_bias'] = c4.number_input('Bias Magnitude', value=0.03 if idx < 2 else 5.0, format='%.3f')
    cfg['use_observer_feedback'] = st.checkbox('Close control loop on Observer Estimate x̂ (Fault-Tolerant Mode)', value=True)
    cfg['noise_std'] = [0.0002, 0.0002, 0.05]
    sensor_mask = tuple(i != idx for i in range(3))
elif choice.startswith('3'):
    st.markdown('**Industrial Question:** How quickly does the skid recover from a sudden downstream consumer-demand surge?')
    cfg['duration'] = 900.0
    c1, c2, c3 = st.columns(3)
    cfg['demand_step_time'] = c1.slider('Demand Step Time (s)', 60, 700, 240, 20)
    cfg['qd_before'] = c2.slider('Demand Before (L/min)', 0.0, 0.20, 0.02, 0.005) * 1e-3 / 60
    cfg['qd_after'] = c3.slider('Demand After (L/min)', 0.0, 0.20, 0.06, 0.005) * 1e-3 / 60
else:
    st.markdown('**Industrial Question:** Evaluate rise time, overshoot, and actuator effort during an operational setpoint change.')
    cfg['duration'] = 900.0
    c1, c2, c3 = st.columns(3)
    cfg['setpoint_step_time'] = c1.slider('Setpoint Step Time (s)', 60, 700, 240, 20)
    st_name = c2.selectbox('Target Variable', ['Tank 1 level', 'Tank 2 level', 'Tank 2 temperature'])
    cfg['setpoint_step_state'] = {'Tank 1 level': 0, 'Tank 2 level': 1, 'Tank 2 temperature': 2}[st_name]
    if cfg['setpoint_step_state'] < 2:
        cfg['step_value'] = c3.slider('New Level Setpoint (m)', 0.05, 0.38, 0.24, 0.005)
    else:
        cfg['step_value'] = c3.slider('New Temp Setpoint (°C)', 20.0, 75.0, 45.0, 0.5)

r = run_and_store(cfg, silent=True)
show_annunciator(r, theme)

if choice.startswith('2'):
    render_block_diagram('observer', r, theme, mode=cfg['mode'], sensor_mask=sensor_mask, height=315)
    if cfg['fault_sensor'] == 2:
        st.error('**Unobservable Fault:** Losing TT-102 leaves Tank 2 temperature unobservable from [LT-101, LT-102] alone (Rank 2/3). A trustworthy virtual temperature sensor cannot be claimed.')
    else:
        st.success('**Observable Fault (Rank 3/3):** The remaining two sensors preserve full observability; the Luenberger observer reconstructs the failed channel.')
else:
    render_block_diagram('controller', r, theme, mode=cfg['mode'], height=315)

render_animated_pid(r, theme, speed=1.5, height=510)
show_metrics(r, theme)
st.plotly_chart(trends_figure(r, theme), use_container_width=True)

if choice.startswith('2'):
    st.subheader('Observer vs. Actual vs. Faulty Sensor Traces')
    st.plotly_chart(observer_figure(r, theme), use_container_width=True)
