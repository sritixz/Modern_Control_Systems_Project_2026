# Stage 11 — Interactive Nonlinear Digital Twin

Stage 11 replaces the old upload-a-MAT-file analytics-only interface with a working interactive simulation laboratory.

## Run locally

From this `Modern_Control_Project_Stage11` folder:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

The browser opens the Stage 11 app. The Stage 10 MAT file is bundled at `data/stage10_integrated_results.mat`; no file upload is required.

## App pages

1. **SCADA Digital Twin (`app.py`)** — Live-reactive industrial buffer & blending skid HMI with a 60 fps animated P&ID, active control block diagram, Light/Dark theme toggle, annunciator strip, and scenario presets.
2. **Case Study & Theory (`1_System_Overview.py`)** — Step-by-step walkthrough from nonlinear plant equations → dynamic Jacobian linearization → interactive Controllability & Observability Lab (toggle sensors live to see rank/singular-value changes) and s-plane pole map.
3. **Controller Laboratory (`2_Controller_Laboratory.py`)** — Live-reactive tuning and side-by-side benchmarking of Classical 3-loop PID vs. Modern MIMO State-Feedback (`LQR`, `LQI`, `Pole Placement`) and Manual mode.
4. **Guided Industrial Experiments (`3_Experiments.py`)** — Normal operation, sensor failure & Luenberger virtual sensing (with observability check), consumer-demand surge, and setpoint-step recovery.
5. **Analytics & Export (`4_Analytics.py`)** — Performance KPIs (ISE, settling time, energy, saturation), observer residual traces, and downloadable simulation CSV.

## Model source and equations

The numerical plant is translated from the Stage 2 MATLAB source:
- `Stage2/matlab/config/project_parameters.m`
- `Stage2/matlab/models/tank_plant_rhs.m`
- `Stage2/matlab/models/transfer_pump_flow.m`
- `Stage2/matlab/models/water_density.m`

The Python plant retains the Stage 2 topology: Tank 2 has a controlled outlet-valve flow **and** a separate independent consumer-demand withdrawal.

States: `x = [h1, h2, T2]`.

Manipulated inputs: `u = [u1, u2, a, Ph]` (Pump 1 command, Pump 2 command, valve opening, heater power).

\[
A_1\dot h_1=q_1-q_{12}
\]
\[
A_2\dot h_2=q_{12}-q_{valve}-q_d
\]
\[
q_1=q_{1,max}u_1,\quad
q_{12}=q_{12,max}u_2\sqrt{\max(0.05,1+k_1(h_1-h_{10})/H_1-k_2(h_2-h_{20})/H_2)}
\]
\[
q_{valve}=C_dA\,a\sqrt{2gh_2}
\]
\[
\dot T_2=\frac{\rho(T_2)c_pq_{12}(T_{in}-T_2)+P_h-UA(T_2-T_{amb})}
{\rho(T_2)c_pA_2\max(h_2,h_{heater,min})}
\]

The water-density relation and parameter values are ported from the MATLAB Stage 2 parameter/model files. Numerical integration uses fixed-step RK4. The Stage 2 illustrative parameters are not measured plant data.

## Controller interpretation

The default PI/PID option is a decoupled teaching controller:
- Pump 1 controls Tank 1 level.
- Pump 2 controls Tank 2 level.
- Heater power controls Tank 2 temperature.
- The outlet valve remains at its selected manual opening unless optional automatic valve trim is enabled.

This nonlinear PI/PID controller is deliberately distinct from the Stage 10 linear state-feedback comparison. Stage 10 `A`, `B`, `E`, `L` and operating-point data are bundled and used for the virtual-sensor observer experiment. The observer is a local linear estimate around the Stage 4/10 nominal point; it is not a nonlinear observer or a safety-rated replacement for an instrument.

## Sensor-failure observability

The app checks observability using the remaining measured outputs and the Stage 4 linearized `A` matrix. If a sensor failure leaves the model unobservable (notably, losing Tank 2 temperature while retaining only the two level measurements), the app explicitly reports that a trustworthy virtual estimate cannot be claimed.

## Validation and limitations

- Python equations/parameters are traceable to Stage 2 MATLAB source.
- Stage 10 MAT data is loaded locally for observer matrices; the app can still run the nonlinear plant if that file is absent.
- The app calculates a trajectory first and then renders the interactive plots. It is not hardware-in-the-loop and does not claim certified safety.
- A cross-language numerical comparison against a fresh MATLAB `ode45` run is still recommended before claiming numerical equivalence. Stage 11 uses fixed-step RK4, so small integration differences are expected.
