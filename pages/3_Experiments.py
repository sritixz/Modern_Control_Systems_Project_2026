import streamlit as st
from ui_common import defaults,run_and_store,show_metrics,trends_figure,load_matlab_reference,observer_figure
from core.plant import Params
st.title('Four Guided Experiments')
st.caption('Each experiment runs the nonlinear plant and explains the engineering question and the plots.')
choice=st.selectbox('Select experiment',['1. Normal operation','2. Sensor failure and virtual sensing','3. Sudden consumer-demand increase','4. Setpoint step and recovery'])
cfg=defaults(); cfg['mode']='PID'; cfg['experiment']=choice.split('. ',1)[1]
if choice.startswith('1'):
    st.markdown('**Question:** Does the plant maintain the requested levels and temperature under nominal operation?')
    cfg['duration']=st.slider('Duration (s)',300,2400,900,100,key='n_dur')
    cfg['setpoints']=[st.number_input('Tank 1 target (m)',0.,.4,.2,.005,key='n_h1'),st.number_input('Tank 2 target (m)',0.,.4,.2,.005,key='n_h2'),st.number_input('Temperature target (°C)',5.,85.,40.,.5,key='n_t')]
elif choice.startswith('2'):
    st.markdown('**Question:** Can the Stage 4 observer reconstruct a failed level measurement from the remaining sensors and the model?')
    cfg['duration']=900.
    cfg['fault_time']=st.slider('Fault start time (s)',60,800,300,20)
    sensor=st.selectbox('Failed sensor',['Tank 1 level','Tank 2 level','Tank 2 temperature'])
    cfg['fault_sensor']=['Tank 1 level','Tank 2 level','Tank 2 temperature'].index(sensor)
    cfg['fault_type']=st.radio('Fault type',['Dropout','Bias'],horizontal=True)
    cfg['fault_bias']=st.number_input('Bias magnitude (m for level / °C for temperature)',value=.02,format='%.4f')
    cfg['noise_std']=[.0002,.0002,.05]
    ref=load_matlab_reference()
    if ref is None: st.warning('Stage 10 observer matrices are missing. The nonlinear plant still runs, but virtual sensing is unavailable.')
    if sensor=='Tank 2 temperature':
        st.warning('The remaining level sensors do not make temperature fully observable in the saved Stage 4 model. The app will flag this rather than claim a valid virtual temperature sensor.')
    st.caption('The estimator uses the Stage 4 linearized A, B, E and L matrices around the nominal operating point. It is a local observer, not a replacement for a physical sensor in a safety system.')
elif choice.startswith('3'):
    st.markdown('**Question:** How does a sudden increase in independent consumer demand disturb Tank 2, and how quickly does the controller recover?')
    cfg['duration']=1200.
    cfg['demand_step_time']=st.slider('Demand step time (s)',60,1000,300,20)
    cfg['qd_before']=st.number_input('Demand before step (L/min)',0.,.2,.02,.005)*1e-3/60
    cfg['qd_after']=st.number_input('Demand after step (L/min)',0.,.2,.05,.005)*1e-3/60
    st.caption('Demand is a separate withdrawal path in the Stage 2 model, not the controlled outlet-valve flow.')
else:
    st.markdown('**Question:** Compare recovery after a setpoint change and observe rise, overshoot, settling and actuator effort.')
    cfg['duration']=1200.
    cfg['setpoint_step_time']=st.slider('Setpoint step time (s)',60,1000,300,20)
    cfg['setpoint_step_state']=st.selectbox('State to step',['Tank 1 level','Tank 2 level','Tank 2 temperature']).__str__()
    cfg['setpoint_step_state']={'Tank 1 level':0,'Tank 2 level':1,'Tank 2 temperature':2}[cfg['setpoint_step_state']]
    cfg['step_value']=st.number_input('New setpoint',value=.22,format='%.4f') if cfg['setpoint_step_state']<2 else st.number_input('New temperature setpoint (°C)',value=45.,format='%.2f')
    st.caption('The reference changes at the selected time; the nonlinear closed-loop trajectory is compared against that reference.')
cfg['dt']=.5
if st.button('Run selected experiment',type='primary'):
    run_and_store(cfg)
if 'simulation' in st.session_state:
    r=st.session_state['simulation']
    st.subheader('Results')
    show_metrics(r)
    st.plotly_chart(trends_figure(r),use_container_width=True)
    if choice.startswith('2'):
        st.markdown('**Virtual sensing interpretation**')
        if cfg['fault_sensor']==2:
            st.error('Temperature is not observable from the remaining two level sensors in the linearized model. A trustworthy temperature estimate cannot be claimed.')
            st.plotly_chart(observer_figure(r),use_container_width=True)
        else:
            st.success('The remaining two outputs are observable for the saved linearized model. The observer uses the Stage 4 linearized model and the available measurements.')
            st.plotly_chart(observer_figure(r),use_container_width=True)
