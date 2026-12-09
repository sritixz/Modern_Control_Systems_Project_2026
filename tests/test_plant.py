import unittest
import numpy as np
from core.plant import Params, rhs, simulate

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

    def test_physical_bounds(self):
        c=self.cfg|{'duration':300,'qd_after':self.p.demandAfter,'demand_step_time':60}
        r=simulate(c,self.p)
        self.assertTrue(np.all((r['x'][:,0]>=0)&(r['x'][:,0]<=self.p.H1)))
        self.assertTrue(np.all((r['x'][:,1]>=0)&(r['x'][:,1]<=self.p.H2)))
        self.assertTrue(np.all((r['x'][:,2]>=self.p.Tmin)&(r['x'][:,2]<=self.p.Tmax)))

if __name__=='__main__':
    unittest.main()
