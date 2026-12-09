import streamlit as st
import pandas as pd
from ui_common import show_metrics,trends_figure,download_results,observer_figure
st.title('Analytics & Export')
if 'simulation' not in st.session_state:
    st.info('Run a simulation first. Results will appear here.')
else:
    r=st.session_state['simulation']; cfg=st.session_state.get('simulation_config',{})
    st.write('Experiment:',cfg.get('experiment','—'),'| Mode:',cfg.get('mode','—'))
    show_metrics(r)
    st.plotly_chart(trends_figure(r),use_container_width=True)
    st.subheader('Observer and sensor traces')
    st.plotly_chart(observer_figure(r),use_container_width=True)
    st.subheader('Performance indicators')
    st.dataframe(pd.DataFrame({'State':['Tank 1 level','Tank 2 level','Tank 2 temperature'],
        'ISE':r['ise'],'Final error':r['final_error'],'Maximum value':[r['max_level'][0],r['max_level'][1],r['temperature_max']]}),hide_index=True,use_container_width=True)
    st.subheader('Download')
    download_results(r)
