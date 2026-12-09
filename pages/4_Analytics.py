import pandas as pd
import streamlit as st
from core.theme import render_theme_toggle
from ui_common import (
    download_results,
    ensure_simulation,
    observer_figure,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(page_title='Analytics & Export | Digital Twin', page_icon='📊', layout='wide')
theme = render_theme_toggle()
r, cfg = ensure_simulation()

st.title('Engineering Analytics & Report Export')
st.write(f"**Scenario:** `{cfg.get('experiment', '—')}` | **Controller:** `{cfg.get('mode', '—')}` | **Duration:** `{cfg.get('duration', 0):.0f} s`")

show_annunciator(r, theme)
show_metrics(r, theme)

st.subheader('Process Trajectory & Actuator Effort')
st.plotly_chart(trends_figure(r, theme), use_container_width=True)

st.subheader('Observer State Estimation & Sensor Residuals')
st.plotly_chart(observer_figure(r, theme), use_container_width=True)

st.subheader('State-by-State Performance Summary')
st.dataframe(
    pd.DataFrame(
        {
            'State': ['Tank 1 level (h1)', 'Tank 2 level (h2)', 'Tank 2 temperature (T2)'],
            'ISE': r['ise'],
            'Settling Time (s)': r['settling_time'],
            'Final Error': r['final_error'],
            'Peak Value': [r['max_level'][0], r['max_level'][1], r['temperature_max']],
        }
    ),
    hide_index=True,
    use_container_width=True,
)

st.subheader('Export Simulation Dataset')
download_results(r)
