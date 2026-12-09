import streamlit as st
from ui_common import tank_figure,trends_figure,show_metrics
st.title('System Overview')
st.caption('The app simulates the nonlinear plant, not merely a precomputed MATLAB plot.')
if 'simulation' not in st.session_state:
    st.info('Run a simulation from the Stage 11 home page first.')
else:
    r=st.session_state['simulation']
    st.plotly_chart(tank_figure(r),use_container_width=True)
    show_metrics(r)
    st.plotly_chart(trends_figure(r),use_container_width=True)
    st.subheader('What the model calculates')
    st.markdown("""
- **Tank 1:** inflow from Pump 1 minus transfer flow from Pump 2.
- **Tank 2:** transfer flow from Pump 2 minus controlled valve flow and independent consumer demand.
- **Tank 2 temperature:** well-mixed energy balance using inlet-water enthalpy, heater power and heat loss to ambient.
- **Physical limits:** tank levels, pump commands, valve opening, heater power and temperature are bounded; the heater is interlocked below the minimum safe water level.
""")
