import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from core.theme import render_theme_toggle
from ui_common import (
    _apply_plotly_theme,
    download_results,
    ensure_simulation,
    observer_figure,
    show_annunciator,
)

st.set_page_config(page_title="Energy & Control Analytics | Solar-PHES", page_icon="📊", layout="wide")
theme = render_theme_toggle()
r, cfg = ensure_simulation()

st.title("Energy Performance & Control Analytics Dashboard")
st.write(f"**Scenario:** `{cfg.get('experiment', '—')}` | **Controller:** `{cfg.get('mode', '—')}` | **Duration:** `{cfg.get('duration', 0):.0f} s`")

show_annunciator(r, theme)

# Required performance cards
st.subheader("Key Energy & Control Performance Indicators")
c1 = st.columns(4)
c1[0].metric("Total Solar Energy Available", f"{r['E_solar_Wh']:.2f} Wh")
c1[1].metric("Total Pumping Energy Consumed", f"{r['E_pump_Wh']:.2f} Wh")
c1[2].metric("Total Generated Electrical Energy", f"{r['E_gen_Wh']:.2f} Wh")
c1[3].metric("Stored Energy (End)", f"{r['E_stored'][-1]:.2f} Wh")

c2 = st.columns(4)
c2[0].metric("Round-Trip Efficiency", f"{r['eta_rt_pct']:.1f}%")
c2[1].metric("Upper Level (Min / Max)", f"{r['min_level'][0]:.3f} / {r['max_level'][0]:.3f} m")
c2[2].metric("Peak Pump / Gen Power", f"{r['P_pump_max']:.0f} / {r['P_gen_max']:.0f} W")
c2[3].metric("Settling Time / Max Error (h_u)", f"{r['settling_time'][0]:.0f} s / {np.max(np.abs(r['error'][:, 0])):.3f} m")

t = r["t"]

# Row 1: Solar vs Load & Upper/Lower Reservoir Levels
col1, col2 = st.columns(2)
with col1:
    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(x=t, y=r["P_solar"], name="Solar Power (W)", line=dict(color=theme["warning"], width=2.2)))
    fig1.add_trace(go.Scatter(x=t, y=r["P_load"], name="Electrical Load (W)", line=dict(color=theme["danger"], dash="dash", width=2.0)))
    fig1.update_layout(title="1. Solar Power vs. Electrical Load", xaxis_title="Time (s)", yaxis_title="Power (W)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig1, theme), use_container_width=True)
    st.caption("Compares renewable solar PV generation against electrical load demand; positive gap indicates surplus for pumping.")

with col2:
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=t, y=r["x"][:, 0], name="Upper Level h_u (m)", line=dict(color=theme["accent"], width=2.2)))
    fig2.add_trace(go.Scatter(x=t, y=r["x"][:, 1], name="Lower Level h_l (m)", line=dict(color=theme["accent_2"], width=2.2)))
    fig2.update_layout(title="2 & 3. Upper and Lower Reservoir Levels vs. Time", xaxis_title="Time (s)", yaxis_title="Level (m)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig2, theme), use_container_width=True)
    st.caption("Tracks water transfer between reservoirs; volume conservation ensures upper rise matches lower drawdown.")

# Row 2: Stored Gravitational Energy & Pumping vs Generated Power
col3, col4 = st.columns(2)
with col3:
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(x=t, y=r["E_stored"], name="Stored Energy (Wh)", line=dict(color=theme["accent"], width=2.4)))
    fig3.add_trace(go.Scatter(x=t, y=r["E_stored_ref"], name="Target Energy (Wh)", line=dict(color=theme["warning"], dash="dash", width=1.6)))
    fig3.update_layout(title="4. Stored Gravitational Energy vs. Time", xaxis_title="Time (s)", yaxis_title="Energy (Wh)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig3, theme), use_container_width=True)
    st.caption("Illustrates how gravitational potential energy increases during pumping and decreases during hydroelectric generation.")

with col4:
    fig4 = go.Figure()
    fig4.add_trace(go.Scatter(x=t, y=r["P_pump"], name="Pumping Power (W)", line=dict(color=theme["accent"], width=2.2)))
    fig4.add_trace(go.Scatter(x=t, y=r["P_gen"], name="Generated Power (W)", line=dict(color=theme["success"], width=2.2)))
    fig4.update_layout(title="5 & 6. Pumping Power vs. Turbine-Generated Power", xaxis_title="Time (s)", yaxis_title="Power (W)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig4, theme), use_container_width=True)
    st.caption("Compares electrical power consumed during charging with electrical power recovered during discharging.")

# Row 3: Turbine Flow & Cumulative Energy / Round-Trip Efficiency
col5, col6 = st.columns(2)
with col5:
    fig5 = go.Figure()
    fig5.add_trace(go.Scatter(x=t, y=r["Q_t"] * 1000.0, name="Turbine Flow Q_t (L/s)", line=dict(color=theme["success"], width=2.2)))
    fig5.add_trace(go.Scatter(x=t, y=r["Q_p"] * 1000.0, name="Pump Flow Q_p (L/s)", line=dict(color=theme["accent"], dash="dot", width=1.8)))
    fig5.update_layout(title="7. Turbine & Pump Hydraulic Flows vs. Time", xaxis_title="Time (s)", yaxis_title="Flow (L/s)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig5, theme), use_container_width=True)
    st.caption("Confirms mutual exclusion between pumping and turbine discharge flows.")

with col6:
    fig6 = go.Figure(data=[
        go.Bar(name="Energy (Wh)", x=["Solar Available", "Pumping Consumed", "Hydro Generated", "Net Losses (Pump-Gen)"],
               y=[r["E_solar_Wh"], r["E_pump_Wh"], r["E_gen_Wh"], max(0.0, r["E_pump_Wh"] - r["E_gen_Wh"])],
               marker_color=[theme["warning"], theme["accent"], theme["success"], theme["danger"]])
    ])
    fig6.update_layout(title=f"8 & 9. Energy Accounting & Round-Trip Efficiency ({r['eta_rt_pct']:.1f}%)", yaxis_title="Energy (Wh)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig6, theme), use_container_width=True)
    st.caption("Quantifies solar input, pumping consumption, recovered electricity, and conversion losses.")

# Row 4: Controller Reference vs Actual & Disturbance Response
col7, col8 = st.columns(2)
with col7:
    fig7 = go.Figure()
    fig7.add_trace(go.Scatter(x=t, y=r["ref"][:, 0], name="Target h_u (m)", line=dict(color=theme["warning"], dash="dash", width=1.8)))
    fig7.add_trace(go.Scatter(x=t, y=r["x"][:, 0], name="Actual h_u (m)", line=dict(color=theme["accent"], width=2.2)))
    fig7.update_layout(title="10. Controller Reference vs. Actual Response (h_u)", xaxis_title="Time (s)", yaxis_title="Level (m)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig7, theme), use_container_width=True)
    st.caption("Evaluates setpoint tracking accuracy, overshoot, and settling behaviour.")

with col8:
    net_solar = r["P_solar"] - r["P_load"]
    net_phes = r["P_gen"] - r["P_pump"]
    fig8 = go.Figure()
    fig8.add_trace(go.Scatter(x=t, y=net_solar, name="Solar - Load Imbalance (W)", line=dict(color=theme["warning"], width=2.0)))
    fig8.add_trace(go.Scatter(x=t, y=net_phes, name="PHES Net Output (P_gen - P_pump) (W)", line=dict(color=theme["accent_2"], width=2.0)))
    fig8.update_layout(title="12. Disturbance Response: Power Imbalance vs. PHES Action", xaxis_title="Time (s)", yaxis_title="Power (W)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig8, theme), use_container_width=True)
    st.caption("Shows how the PHES system absorbs positive solar surpluses (negative net PHES) and supplies power during deficits.")

# Row 5: State-Estimation Error & Observer Traces
st.subheader("11. State-Estimation Error & Observer Performance")
est_err = r["x"] - r["xhat"]
fig_err = go.Figure()
fig_err.add_trace(go.Scatter(x=t, y=est_err[:, 0], name="e(h_u) [m]", line=dict(color=theme["accent"], width=2.0)))
fig_err.add_trace(go.Scatter(x=t, y=est_err[:, 1], name="e(h_l) [m]", line=dict(color=theme["accent_2"], width=2.0)))
fig_err.add_trace(go.Scatter(x=t, y=est_err[:, 2] / 10.0, name="e(ω)/10 [rad/s]", line=dict(color=theme["warning"], width=1.8)))
fig_err.update_layout(title="Observer State-Estimation Error (x - x̂)", xaxis_title="Time (s)", yaxis_title="Error", height=300)
st.plotly_chart(_apply_plotly_theme(fig_err, theme), use_container_width=True)
st.plotly_chart(observer_figure(r, theme), use_container_width=True)

# Automatic interpretation
st.subheader("Automatic Engineering Interpretation")
st.info(
    f"In this **{cfg.get('mode', '—')}** run over **{cfg.get('duration', 0):.0f} s**, "
    f"total available solar energy was **{r['E_solar_Wh']:.1f} Wh**, of which **{r['E_pump_Wh']:.1f} Wh** drove pumping "
    f"and **{r['E_gen_Wh']:.1f} Wh** was recovered via hydroelectric generation (round-trip efficiency **{r['eta_rt_pct']:.1f}%**). "
    f"Upper reservoir level stayed within **[{r['min_level'][0]:.3f}, {r['max_level'][0]:.3f}] m** with settling time **{r['settling_time'][0]:.0f} s**."
)

if st.session_state.get("saved_runs"):
    st.subheader("Pinned Experiment Comparison")
    cmp_df = pd.DataFrame.from_dict(st.session_state["saved_runs"], orient="index")
    st.dataframe(cmp_df, use_container_width=True)

st.subheader("Export Simulation Dataset")
download_results(r)
