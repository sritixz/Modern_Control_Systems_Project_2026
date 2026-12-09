import streamlit as st
from core.plant import Params
from ui_common import defaults, run_and_store, tank_figure, trends_figure, show_metrics, load_matlab_reference

st.set_page_config(page_title='Stage 11 | Nonlinear Digital Twin',page_icon='🧪',layout='wide')
st.title('Stage 11 — Two-Tank Nonlinear Digital Twin')
st.caption('Interactive simulation laboratory • MATLAB Stage 2 plant equations • Stage 4/10 observer reference')

st.info('This app runs the nonlinear two-tank thermal-hydraulic model directly in Python. It does not require uploading a previous result file. The Stage 10 MAT file is bundled only to provide the validated linear model and observer matrices for estimation experiments.')

with st.sidebar:
    st.header('Simulation setup')
    cfg=defaults()
    st.subheader('Physical plant parameters')
    A1=st.number_input('Tank 1 cross-sectional area (m²)',0.003,0.05,0.010,0.001,format='%.3f')
    A2=st.number_input('Tank 2 cross-sectional area (m²)',0.003,0.05,0.010,0.001,format='%.3f')
    H1=st.number_input('Tank 1 maximum height (m)',0.10,0.80,0.40,0.01)
    H2=st.number_input('Tank 2 maximum height (m)',0.10,0.80,0.40,0.01)
    q1mult=st.slider('Pump 1 maximum-flow multiplier',0.5,1.5,1.0,0.05)
    q2mult=st.slider('Pump 2 maximum-flow multiplier',0.5,1.5,1.0,0.05)
    UA=st.number_input('Tank 2 heat-loss coefficient UA (W/K)',0.0,3.0,0.50,0.05)
    Tin=st.number_input('Inlet water temperature (°C)',5.0,80.0,35.0,1.0)
    Tamb=st.number_input('Ambient temperature (°C)',-5.0,50.0,22.0,1.0)
    cfg['plant_params']={'A1':A1,'A2':A2,'H1':H1,'H2':H2,
        'q1max':Params().q1max*q1mult,'q12max':Params().q12max*q2mult,
        'UA':UA,'Tin':Tin,'Tamb':Tamb}
    cfg['mode']=st.radio('Operating mode',['PID','Manual'],horizontal=True)
    cfg['duration']=st.slider('Duration (seconds)',120,3600,900,120)
    animation_speed=st.slider('Tank animation speed',0.5,4.0,1.0,0.5)
    cfg['dt']=st.select_slider('Integration time step (s)',options=[0.1,0.2,0.5,1.0,2.0],value=0.5)
    st.subheader('Initial conditions')
    cfg['initial']=[st.number_input('Tank 1 initial level (m)',0.0,float(H1),min(.2,float(H1)),.01),
                    st.number_input('Tank 2 initial level (m)',0.0,float(H2),min(.2,float(H2)),.01),
                    st.number_input('Tank 2 initial temperature (°C)',5.0,85.0,40.0,.5)]
    st.subheader('Setpoints')
    cfg['setpoints']=[st.number_input('Tank 1 level SP (m)',0.0,float(H1),min(.2,float(H1)),.005),
                      st.number_input('Tank 2 level SP (m)',0.0,float(H2),min(.2,float(H2)),.005),
                      st.number_input('Temperature SP (°C)',5.0,85.0,40.0,.5)]
    st.subheader('Actuators')
    cfg['manual']=[st.slider('Pump 1 command',0.,1.,.5,.01),st.slider('Pump 2 command',0.,1.,.5,.01),
                   st.slider('Outlet valve opening',0.,1.,.25,.01),st.slider('Heater power (W)',0.,100.,float(Params().heater0),1.)]
    cfg['valve_command']=cfg['manual'][2]
    cfg['valve_auto']=st.checkbox('Enable automatic outlet-valve trim (PID mode)',False)
    st.subheader('PID tuning')
    cfg['kp']=[st.number_input('Kp — Tank 1',0.,200.,18.),st.number_input('Kp — Tank 2',0.,200.,24.),st.number_input('Kp — Temperature',0.,50.,5.)]
    cfg['ki']=[st.number_input('Ki — Tank 1',0.,2.,.015,format='%.4f'),st.number_input('Ki — Tank 2',0.,2.,.025,format='%.4f'),st.number_input('Ki — Temperature',0.,5.,.15,format='%.3f')]
    cfg['kd']=[0.,0.,0.]
    run=st.button('▶ Run simulation',type='primary',use_container_width=True)
    reset=st.button('↺ Reset app results',use_container_width=True)
if reset:
    st.session_state.pop('simulation',None)
    st.session_state.pop('simulation_config',None)
    st.rerun()

if run:
    run_and_store(cfg)

if 'simulation' not in st.session_state:
    st.subheader('Live process model')
    st.write('Configure the plant in the sidebar and run a simulation. You can change initial levels, temperature, setpoints, pump commands, valve opening, heater power and PID tuning.')
    st.markdown('**Process path**')
    st.code('Reservoir → Pump 1 → Tank 1 → Pump 2 → Tank 2 → Controlled outlet\\n                                             ↘ Independent consumer-demand withdrawal\\n                                             ↘ Tank 2 heater')
    st.markdown('**Model states:** Tank 1 level, Tank 2 level, Tank 2 temperature.')
    st.markdown('**Manipulated inputs:** Pump 1, Pump 2, outlet valve and heater power.')
    ref=load_matlab_reference()
    if ref:
        st.success('Stage 10 MATLAB state-space and observer data found. Observer-assisted sensor-fault experiments are enabled.')
    else:
        st.warning('Stage 10 data not found. Core nonlinear simulation still works; observer experiments are disabled.')
else:
    r=st.session_state['simulation']
    st.subheader('Simulated process state')
    st.plotly_chart(tank_figure(r,animation_speed),use_container_width=True)
    show_metrics(r)
    st.plotly_chart(trends_figure(r),use_container_width=True)
    st.caption('The simulation is calculated first and then displayed as an interactive trajectory. The plotted trajectory is generated by the nonlinear plant equations.')
