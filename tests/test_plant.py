import unittest
import numpy as np
from core.plant import Params, rhs, simulate
from core.analysis import linearize_plant, controllability_analysis, observability_analysis

class PlantTests(unittest.TestCase):
    def setUp(self):
        self.p=Params()
        self.x0=np.array([.2,.2,40.])
        self.u0=np.array([.5,.5,.25,self.p.heater0])
        self.cfg={'dt':.5,'duration':120,'initial':self.x0.tolist(),'setpoints':self.x0.tolist(),
            'mode':'PID','experiment':'Normal operation','manual':self.u0.tolist(),
            'kp':[18,24,5],'ki':[.015,.025,.15],'kd':[0,0,0],
            'valve_command':.25,'valve_auto':False,'qd_before':self.p.qd0,
            'qd_after':self.p.qd0,'demand_step_time':121,'noise_std':[0,0,0],'seed':2026}

    def test_nominal_equilibrium(self):
        self.assertLess(np.linalg.norm(rhs(0,self.x0,self.u0,self.p.qd0,self.p)),1e-12)

    def test_nominal_trajectory(self):
        r=simulate(self.cfg,self.p)
        self.assertLess(np.max(np.abs(r['x']-self.x0)),1e-8)
        self.assertEqual(r['flows'].shape,(len(r['t']),4))

    def test_physical_bounds(self):
        c=self.cfg|{'duration':300,'qd_after':self.p.demandAfter,'demand_step_time':60}
        r=simulate(c,self.p)
        self.assertTrue(np.all((r['x'][:,0]>=0)&(r['x'][:,0]<=self.p.H1)))
        self.assertTrue(np.all((r['x'][:,1]>=0)&(r['x'][:,1]<=self.p.H2)))
        self.assertTrue(np.all((r['x'][:,2]>=self.p.Tmin)&(r['x'][:,2]<=self.p.Tmax)))

    def test_controllability_and_observability(self):
        lin=linearize_plant(self.x0,self.u0,self.p.qd0,self.p)
        ctrb=controllability_analysis(lin['A'],lin['B'][:,[0,1,3]])
        self.assertTrue(ctrb['is_controllable'])
        self.assertEqual(ctrb['rank'],3)
        obsv_full=observability_analysis(lin['A'],(True,True,True))
        self.assertTrue(obsv_full['is_observable'])
        obsv_no_t2=observability_analysis(lin['A'],(True,True,False))
        self.assertFalse(obsv_no_t2['is_observable'])
        self.assertEqual(obsv_no_t2['rank'],2)
        self.assertEqual(obsv_no_t2['observable_states'],[True,True,False])

    def test_modern_controllers_lqr_and_pp(self):
        for mode in ('LQR','LQI','Pole Placement'):
            c=self.cfg|{'mode':mode,'duration':450,'setpoints':[0.22,0.21,42.0]}
            r=simulate(c,self.p)
            self.assertLess(np.linalg.norm(r['final_error']),0.05)

    def test_heater_low_level_interlock(self):
        c=self.cfg|{'mode':'Manual','duration':20,'initial':[0.2,0.01,40.0],'manual':[0.0,0.0,0.5,100.0]}
        r=simulate(c,self.p)
        self.assertTrue(np.all(r['u'][:,3]==0.0))
        self.assertTrue(np.all(r['interlock']))

if __name__=='__main__':
    unittest.main()
