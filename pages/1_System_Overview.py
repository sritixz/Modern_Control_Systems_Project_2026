import numpy as np
import pandas as pd
import streamlit as st
from core.analysis import controllability_analysis, eigen_analysis, observability_analysis
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import ensure_simulation, pole_zero_figure, show_annunciator

st.set_page_config(page_title='Case Study & Theory | Digital Twin', page_icon='📐', layout='wide')
theme = render_theme_toggle()
r, cfg = ensure_simulation()

st.title('Step-by-Step Control Theory Case Study')
st.caption('Interactive walkthrough: Nonlinearities → Jacobian Linearization → Controllability & Observability → Observer Design')
show_annunciator(r, theme)

tab1, tab2, tab3 = st.tabs([
    '1. Nonlinear Plant & P&ID',
    '2. Linearization & State-Space',
    '3. Controllability & Observability Lab',
])

with tab1:
    st.markdown('### Stage 1: Nonlinear Thermal-Hydraulic Skid')
    st.markdown(
        """
        In industrial buffer & blending skids, mass and energy balances introduce **four key nonlinearities**:
        1. **Torricelli Outlet Flow:** $q_{\\text{valve}} = C_d A\\,a\\sqrt{2 g h_2}$ (square-root head dependence)
        2. **Head-Coupled Transfer Pump:** $q_{12} = q_{12,\\max} u_2 \\sqrt{\\max(0.05, 1 + k_1\\Delta h_1 - k_2\\Delta h_2)}$
        3. **Temperature-Dependent Water Density:** $\\rho(T_2)$ & bilinear thermal advection $q_{12}(T_{\\text{in}} - T_2)$
        4. **Hard Physical Bounds & Safety Interlock:** $u \\in [0,1]$, $P_h = 0$ whenever $h_2 < h_{\\text{min}}$ (prevents dry-fire)
        """
    )
    render_block_diagram('nonlinear', r, theme, mode=cfg['mode'], height=315)
    render_animated_pid(r, theme, speed=1.0, height=515)

with tab2:
    st.markdown('### Stage 2: Dynamic Jacobian Linearization')
    st.caption('Computed dynamically around the active operating point and physical parameters from your sidebar.')
    lin = r['linear_model']
    A, B, E = lin['A'], lin['B'], lin['E']

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('**State Matrix $A$ (3×3)**')
        st.dataframe(pd.DataFrame(np.round(A, 5), index=['h1', 'h2', 'T2'], columns=['h1', 'h2', 'T2']), use_container_width=True)
    with c2:
        st.markdown('**Input Matrix $B$ (3×4)**')
        st.dataframe(pd.DataFrame(np.round(B, 5), index=['h1', 'h2', 'T2'], columns=['u1', 'u2', 'valve', 'Ph']), use_container_width=True)
    with c3:
        st.markdown('**Disturbance Matrix $E$ (3×1)**')
        st.dataframe(pd.DataFrame(np.round(E, 5), index=['h1', 'h2', 'T2'], columns=['qd']), use_container_width=True)

    eig_info = eigen_analysis(A)
    st.plotly_chart(pole_zero_figure(A, r.get('cl_eigenvalues'), theme), use_container_width=True)
    st.info(
        f"Open-loop eigenvalues: `{np.round(eig_info['eigenvalues'], 5).tolist()}` — "
        f"System is **{'asymptotically stable' if eig_info['is_stable'] else 'unstable / marginally stable'}** locally."
    )

with tab3:
    st.markdown('### Stage 3: Interactive Controllability & Observability Lab')
    st.write('Toggle physical sensors ON/OFF below to see how sensor loss affects Kalman Observability rank $\\text{rank}(\\mathcal{O})$ in real time.')

    sc1, sc2, sc3 = st.columns(3)
    s_h1 = sc1.checkbox('LT-101: Tank 1 Level Sensor (h1)', value=True)
    s_h2 = sc2.checkbox('LT-102: Tank 2 Level Sensor (h2)', value=True)
    s_t2 = sc3.checkbox('TT-102: Tank 2 Temp Sensor (T2)', value=True)
    mask = (s_h1, s_h2, s_t2)

    A = r['linear_model']['A']
    B3 = r['linear_model']['B'][:, [0, 1, 3]]
    ctrb = controllability_analysis(A, B3)
    obsv = observability_analysis(A, mask)

    r_preview = dict(r)
    r_preview['obsv_info'] = obsv
    r_preview['ctrb_info'] = ctrb
    render_block_diagram('linearization', r_preview, theme, sensor_mask=mask, height=315)

    m1, m2 = st.columns(2)
    with m1:
        st.markdown(f"#### Controllability Matrix $\\mathcal{{C}}$ — Rank `{ctrb['rank']} / {ctrb['n']}`")
        if ctrb['is_controllable']:
            st.success('Full state controllability achieved with [Pump 1, Pump 2, Heater].')
        else:
            st.error('System is NOT fully controllable.')
        st.write(f"Condition number: `{ctrb['condition_number']:.3e}`")
        st.write(f"Singular values: `{np.round(ctrb['singular_values'], 5).tolist()}`")

    with m2:
        st.markdown(f"#### Observability Matrix $\\mathcal{{O}}$ — Rank `{obsv['rank']} / {obsv['n']}`")
        if obsv['is_observable']:
            st.success('Full state observability: Luenberger observer can reconstruct all 3 states.')
        else:
            unobs = [name for name, ok in zip(['h1', 'h2', 'T2'], obsv['observable_states']) if not ok]
            st.error(f"Unobservable configuration! Unobservable state(s): **{', '.join(unobs)}**")
        st.write(f"Singular values: `{np.round(obsv['singular_values'], 5).tolist()}`")
