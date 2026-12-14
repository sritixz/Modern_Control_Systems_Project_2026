import numpy as np
import pandas as pd
import streamlit as st
from core.analysis import controllability_analysis, eigen_analysis, observability_analysis
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import ensure_simulation, pole_zero_figure, show_annunciator

st.set_page_config(page_title="System Overview & Theory | Solar-PHES", page_icon="📐", layout="wide")
theme = render_theme_toggle()
r, cfg = ensure_simulation()

st.title("System Overview & Modern Control Modelling")
st.caption("Nonlinear PHES dynamics → Jacobian linearization → Controllability, Observability & Stability")
show_annunciator(r, theme)

tab1, tab2, tab3 = st.tabs([
    "1. Nonlinear PHES Plant",
    "2. Linearization & State-Space",
    "3. Controllability & Observability Lab",
])

with tab1:
    st.markdown("### Nonlinear Solar-Powered Pumped Hydro Model")
    st.markdown(
        """
        **State Vector:** $x = [h_u,\\; h_l,\\; \\omega]^T$ (upper reservoir level, lower reservoir level, turbine-generator speed)

        **Manipulated Inputs:** $u = [u_p,\\; a_t]^T$ (normalized pump command, turbine gate opening)

        **External Disturbances:** $d = [P_{\\text{solar}},\\; P_{\\text{load}}]^T$

        1. **Reservoir Mass Balance:**
           $$A_u \\frac{dh_u}{dt} = Q_p - Q_t, \\qquad A_l \\frac{dh_l}{dt} = Q_t - Q_p$$
        2. **Hydraulic & Electrical Power:**
           $$P_h = \\rho g Q_t H_{\\text{net}}, \\qquad P_{\\text{gen}} = \\eta_t \\eta_g \\rho g Q_t H_{\\text{net}}, \\qquad P_{\\text{pump}} = \\frac{\\rho g Q_p H_{\\text{net}}}{\\eta_p}$$
        3. **Turbine-Generator Rotational Dynamics:**
           $$J \\frac{d\\omega}{dt} = T_t - T_g - B_m \\omega$$
        4. **Energy Accounting & Round-Trip Efficiency:**
           $$E_{\\text{pump}} = \\int P_{\\text{pump}}\\,dt, \\qquad E_{\\text{gen}} = \\int P_{\\text{gen}}\\,dt, \\qquad \\eta_{\\text{RT}} = \\frac{E_{\\text{gen}}}{E_{\\text{pump}}} \\times 100\\%$$
        """
    )
    render_block_diagram("nonlinear", r, theme, mode=cfg["mode"], height=310)
    render_animated_pid(r, theme, speed=1.0, height=565)

with tab2:
    st.markdown("### Dynamic Jacobian Linearization")
    st.caption("Linearized around the nominal generating operating point (h_u0, h_l0, ω0) with active plant parameters.")
    lin = r["linear_model"]
    A, B, E = lin["A"], lin["B"], lin["E"]

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**State Matrix $A$ (3×3)**")
        st.dataframe(pd.DataFrame(np.round(A, 5), index=["h_u", "h_l", "ω"], columns=["h_u", "h_l", "ω"]), use_container_width=True)
    with c2:
        st.markdown("**Input Matrix $B$ (3×2)**")
        st.dataframe(pd.DataFrame(np.round(B, 5), index=["h_u", "h_l", "ω"], columns=["u_p", "a_t"]), use_container_width=True)
    with c3:
        st.markdown("**Disturbance Matrix $E$ (3×2)**")
        st.dataframe(pd.DataFrame(np.round(E, 5), index=["h_u", "h_l", "ω"], columns=["P_solar", "P_load"]), use_container_width=True)

    st.markdown("**Controllable 2-State Subsystem $[h_u, \\omega]^T$ (after eliminating conserved volume $A_u h_u + A_l h_l = V_{\\text{tot}}$)**")
    sc1, sc2 = st.columns(2)
    sc1.dataframe(pd.DataFrame(np.round(lin["A_sub"], 5), index=["h_u", "ω"], columns=["h_u", "ω"]), use_container_width=True)
    sc2.dataframe(pd.DataFrame(np.round(lin["B_sub"], 5), index=["h_u", "ω"], columns=["u_p", "a_t"]), use_container_width=True)

    eig_info = eigen_analysis(A)
    st.plotly_chart(pole_zero_figure(A, r.get("cl_eigenvalues"), theme), use_container_width=True)
    st.info(
        f"Open-loop eigenvalues (full 3-state): `{np.round(eig_info['eigenvalues'], 5).tolist()}` — "
        "Note the structural zero eigenvalue corresponding to closed-loop water volume conservation $A_u h_u + A_l h_l = \\text{const}$."
    )

with tab3:
    st.markdown("### Interactive Controllability & Observability Lab")
    st.write("Toggle physical sensors ON/OFF to inspect Kalman Observability rank $\\text{rank}(\\mathcal{O})$ in real time.")

    sc1, sc2, sc3 = st.columns(3)
    s_hu = sc1.checkbox("Upper Reservoir Level Sensor (h_u)", value=True)
    s_hl = sc2.checkbox("Lower Reservoir Level Sensor (h_l)", value=True)
    s_om = sc3.checkbox("Turbine-Generator Speed Sensor (ω)", value=True)
    mask = (s_hu, s_hl, s_om)

    A = r["linear_model"]["A"]
    ctrb_sub = controllability_analysis(r["linear_model"]["A_sub"], r["linear_model"]["B_sub"])
    ctrb_full = controllability_analysis(A, r["linear_model"]["B"])
    obsv = observability_analysis(A, mask)

    r_preview = dict(r)
    r_preview["obsv_info"] = obsv
    r_preview["ctrb_info"] = ctrb_sub
    render_block_diagram("linearization", r_preview, theme, sensor_mask=mask, height=310)

    m1, m2 = st.columns(2)
    with m1:
        st.markdown(f"#### Controllability — Subsystem Rank `{ctrb_sub['rank']} / {ctrb_sub['n']}` (Full 3-state: `{ctrb_full['rank']}/{ctrb_full['n']}`)")
        if ctrb_sub["is_controllable"]:
            st.success("Full controllability of [h_u, ω] is achieved using [u_p, a_t]. (The 3rd state h_l is coupled by volume conservation.)")
        else:
            st.error("Subsystem is NOT fully controllable.")
        st.write(f"Subsystem singular values: `{np.round(ctrb_sub['singular_values'], 5).tolist()}`")

    with m2:
        st.markdown(f"#### Observability Matrix $\\mathcal{{O}}$ — Rank `{obsv['rank']} / {obsv['n']}`")
        if obsv["is_observable"]:
            st.success("Full state observability: Luenberger observer can reconstruct all 3 states [h_u, h_l, ω].")
        else:
            unobs = [name for name, ok in zip(["h_u", "h_l", "ω"], obsv["observable_states"]) if not ok]
            st.error(f"Unobservable configuration! Unobservable state(s): **{', '.join(unobs)}**")
        st.write(f"Singular values: `{np.round(obsv['singular_values'], 5).tolist()}`")
