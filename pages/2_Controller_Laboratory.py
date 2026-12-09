import streamlit as st
import numpy as np
from ui_common import defaults,run_and_store,show_metrics,trends_figure
from core.plant import simulate,Params
st.title('Controller Laboratory')
st.caption('Compare manual operation with independently tuned level and temperature PI/PID loops on the nonlinear plant.')
base=defaults()
with st.form('controller_form'):
    duration=st.slider('Simulation duration (s)',300,2400,900,100)
    dt=st.select_slider('Time step (s)',[.1,.2,.5,1.0],value=.5)
    h1=st.number_input('Tank 1 setpoint (m)',0.,.4,.2,.005)
    h2=st.number_input('Tank 2 setpoint (m)',0.,.4,.22,.005)
    temp=st.number_input('Tank 2 temperature setpoint (°C)',5.,85.,40.,.5)
    st.markdown('**PID gains**')
    a,b,c=st.columns(3)
    kp=[a.number_input('Kp h1',0.,200.,18.),b.number_input('Kp h2',0.,200.,24.),c.number_input('Kp T2',0.,50.,5.)]
    ki=[a.number_input('Ki h1',0.,2.,.015,format='%.4f'),b.number_input('Ki h2',0.,2.,.025,format='%.4f'),c.number_input('Ki T2',0.,5.,.15,format='%.3f')]
    valve=st.slider('Fixed outlet valve opening',0.,1.,.25,.01)
    auto=st.checkbox('Enable automatic valve trim',False)
    submitted=st.form_submit_button('Run tuned controller')
if submitted:
    cfg=base|{'mode':'PID','duration':duration,'dt':dt,'setpoints':[h1,h2,temp],
              'kp':kp,'ki':ki,'valve_command':valve,'valve_auto':auto,'experiment':'Controller tuning'}
    run_and_store(cfg)
if 'simulation' in st.session_state:
    r=st.session_state['simulation']; show_metrics(r); st.plotly_chart(trends_figure(r),use_container_width=True)
st.subheader('Control allocation')
st.write('The baseline decoupled controller uses Pump 1 for Tank 1 level, Pump 2 for Tank 2 level, and heater power for Tank 2 temperature. The outlet valve is held at its selected opening unless automatic valve trim is enabled. This is a practical multi-loop teaching controller, not the same as the Stage 10 linear state-feedback experiment.')
