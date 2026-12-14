# Solar-Powered Pumped Hydro Energy Storage and Intelligent Control System

An interactive digital twin for renewable energy storage, hydroelectric generation, and modern control engineering, built with Python, Streamlit, SciPy, and Plotly.

## Project Overview

This project presents an intelligent solar-powered pumped hydro energy storage (PHES) system designed to manage the intermittent nature of solar energy:
- **Charging (Pumping Mode):** Surplus solar electricity drives a pump that lifts water from the lower reservoir to the upper reservoir, storing gravitational potential energy.
- **Discharging (Generation Mode):** When solar generation drops or electrical demand rises, stored water is released through a penstock and hydro turbine coupled to a generator to supply the electrical load.
- **Intelligent Control:** Continuously monitors reservoir levels, solar availability, electrical demand, turbine speed, and stored energy using nonlinear simulation, Jacobian linearization, state estimation, and optimal control.

## Run Locally

From the `Modern_Control_Project_Stage11` folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Application Pages

1. **System Overview (`app.py` & `pages/1_System_Overview.py`)** — Project introduction, animated 9-component Solar-PHES process diagram, operating mode indicators, energy metrics, nonlinear equations, Jacobian linearization, and interactive Controllability & Observability Lab.
2. **Controller Laboratory (`pages/2_Controller_Laboratory.py`)** — Live-reactive comparison of `LQR`, `LQI`, `Pole Placement`, `PID` (with anti-windup), `Open-Loop`, and `Manual` modes with working setpoint `+/-` controls and gain inspection.
3. **Guided Experiments (`pages/3_Experiments.py`)** — Four professor-facing engineering experiments:
   - Experiment 1: Normal Solar-to-Hydro Energy Storage Cycle
   - Experiment 2: Sudden Solar Power Drop and Load Disturbance
   - Experiment 3: Reservoir Sensor Failure and Observer-Based State Estimation
   - Experiment 4: Stored Energy Setpoint Tracking
4. **Analytics (`pages/4_Analytics.py`)** — 12 energy and control performance plots, energy-accounting KPIs, experiment comparison table, automatic engineering interpretation, and CSV export.

## Mathematical Model Summary

- **States:** $x = [h_u, h_l, \omega]^T$ (upper reservoir level, lower reservoir level, turbine-generator speed)
- **Inputs:** $u = [u_p, a_t]^T$ (normalized pump command, turbine gate opening)
- **Disturbances:** $d = [P_{\text{solar}}, P_{\text{load}}]^T$
- **Mass Balance:** $A_u \dot{h}_u = Q_p - Q_t$, $A_l \dot{h}_l = Q_t - Q_p$
- **Rotational Dynamics:** $J \dot{\omega} = T_t - T_g - B_m \omega$
- **Energy Accounting:** $E_{\text{pump}} = \int P_{\text{pump}}\,dt$, $E_{\text{gen}} = \int P_{\text{gen}}\,dt$, $\eta_{\text{RT}} = (E_{\text{gen}} / E_{\text{pump}}) \times 100\%$

> **Note:** No PHES MATLAB parameter file was present in this repository (`data/stage10_integrated_results.mat` belonged to the prior thermal-hydraulic plant). All PHES physical parameters in `core/plant.py` are illustrative, unit-consistent pilot-scale digital-twin values, and all linearized matrices and controller/observer gains are computed dynamically from them.
