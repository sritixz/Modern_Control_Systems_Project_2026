import unittest
import numpy as np
from core.plant import Params, flows_and_powers, rhs, simulate, stored_energy_Wh
from core.analysis import (
    controllability_analysis,
    design_lqi,
    design_lqr,
    design_observer,
    design_pole_placement,
    linearize_plant,
    observability_analysis,
)


class PHESPlantTests(unittest.TestCase):
    def setUp(self):
        self.p = Params()
        self.base_cfg = {
            "dt": 1.0,
            "duration": 200.0,
            "initial": [1.0, 1.0, 0.0],
            "setpoints": [1.2, 0.8, 55.0],
            "mode": "LQR",
            "experiment": "Setpoint Tracking",
            "enable_second_step": False,
            "sp_initial": 1.0,
            "step_value": 1.2,
            "setpoint_step_time": 20.0,
            "P_solar": 1000.0,
            "P_load": 350.0,
            "noise_std": [0.0, 0.0, 0.0],
            "seed": 2026,
        }

    def test_pumping_mass_conservation(self):
        cfg = self.base_cfg | {"mode": "Manual", "manual": [0.7, 0.0], "duration": 60.0}
        r = simulate(cfg, self.p)
        du = r["x"][-1, 0] - r["x"][0, 0]
        dl = r["x"][-1, 1] - r["x"][0, 1]
        self.assertGreater(du, 0.0)
        self.assertLess(dl, 0.0)
        self.assertAlmostEqual(self.p.Au * du, -self.p.Al * dl, places=6)

    def test_generation_mass_conservation(self):
        cfg = self.base_cfg | {"mode": "Manual", "manual": [0.0, 0.7], "duration": 60.0}
        r = simulate(cfg, self.p)
        du = r["x"][-1, 0] - r["x"][0, 0]
        dl = r["x"][-1, 1] - r["x"][0, 1]
        self.assertLess(du, 0.0)
        self.assertGreater(dl, 0.0)
        self.assertAlmostEqual(self.p.Au * du, -self.p.Al * dl, places=6)

    def test_no_simultaneous_pumping_and_generation(self):
        cfg = self.base_cfg | {"mode": "Manual", "manual": [0.8, 0.8], "duration": 40.0}
        r = simulate(cfg, self.p)
        self.assertTrue(np.all(r["Q_p"] * r["Q_t"] == 0.0))

    def test_zero_turbine_power_when_no_flow_and_rest(self):
        fp = flows_and_powers([1.0, 1.0, 0.0], [0.5, 0.0], self.p)
        self.assertEqual(fp["Q_t"], 0.0)
        self.assertEqual(fp["P_gen"], 0.0)

    def test_physical_bounds_respected(self):
        cfg = self.base_cfg | {"mode": "Manual", "manual": [1.0, 0.0], "initial": [1.95, 0.15, 0.0], "duration": 100.0}
        r = simulate(cfg, self.p)
        self.assertTrue(np.all((r["x"][:, 0] >= 0.0) & (r["x"][:, 0] <= self.p.Hu)))
        self.assertTrue(np.all((r["x"][:, 1] >= 0.0) & (r["x"][:, 1] <= self.p.Hl)))

    def test_round_trip_efficiency_below_100_percent(self):
        # Pump for 150s, then generate for 150s from same starting level
        cfg = self.base_cfg | {
            "experiment": "Normal Solar-to-Hydro Cycle",
            "duration": 400.0,
            "switch_time": 200.0,
            "initial": [1.0, 1.0, 0.0],
            "hu_charge_sp": 1.25,
            "hu_discharge_sp": 1.00,
        }
        r = simulate(cfg, self.p)
        self.assertGreater(r["E_pump_Wh"], 0.0)
        self.assertGreater(r["E_gen_Wh"], 0.0)
        self.assertLess(r["eta_rt_pct"], 100.0)

    def test_linearization_controllability_and_observability(self):
        x0 = np.array([self.p.hu0, self.p.hl0, self.p.omega0])
        u0 = np.array([0.0, self.p.at0])
        d0 = np.array([self.p.P_solar0, self.p.P_load0])
        lin = linearize_plant(x0, u0, d0, self.p)

        ctrb_sub = controllability_analysis(lin["A_sub"], lin["B_sub"])
        self.assertTrue(ctrb_sub["is_controllable"])
        self.assertEqual(ctrb_sub["rank"], 2)

        obsv_full = observability_analysis(lin["A"], (True, True, True))
        self.assertTrue(obsv_full["is_observable"])
        self.assertEqual(obsv_full["rank"], 3)

        obsv_no_levels = observability_analysis(lin["A"], (False, False, True))
        self.assertFalse(obsv_no_levels["is_observable"])
        self.assertLess(obsv_no_levels["rank"], 3)

    def test_all_controllers_and_experiments(self):
        for mode in ("LQR", "LQI", "Pole Placement", "PID", "Open-Loop"):
            cfg = self.base_cfg | {"mode": mode, "duration": 240.0}
            r = simulate(cfg, self.p)
            self.assertTrue(np.all(np.isfinite(r["x"])))
            self.assertTrue(np.all((r["u"] >= 0.0) & (r["u"] <= 1.0)))

        for exp in (
            "Normal Solar-to-Hydro Cycle",
            "Sudden Solar Drop & Load Disturbance",
            "Setpoint Tracking",
        ):
            cfg = self.base_cfg | {"experiment": exp, "duration": 300.0}
            r = simulate(cfg, self.p)
            self.assertTrue(np.all(np.isfinite(r["E_stored"])))


if __name__ == "__main__":
    unittest.main()
