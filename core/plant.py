"""Nonlinear two-tank thermal-hydraulic plant translated from Stage 2 MATLAB."""
from dataclasses import dataclass, asdict
import numpy as np
from scipy.integrate import trapezoid

@dataclass
class Params:
    A1: float = 0.010
    A2: float = 0.010
    H1: float = 0.40
    H2: float = 0.40
    hMin: float = 0.005
    heaterMinLevel: float = 0.030
    g: float = 9.81
    q1max: float = 0.20e-3/60
    q12max: float = 0.20e-3/60
    transferHeadGain1: float = 0.50
    transferHeadGain2: float = 0.50
    CdA: float = (0.08e-3/60)/(0.25*np.sqrt(2*9.81*0.20))
    cp: float = 4180.0
    UA: float = 0.50
    Tin: float = 35.0
    Tamb: float = 22.0
    Tmin: float = 5.0
    Tmax: float = 85.0
    heaterMax: float = 100.0
    h10: float = 0.20
    h20: float = 0.20
    u10: float = 0.50
    u20: float = 0.50
    valve0: float = 0.25
    qd0: float = 0.02e-3/60
    demandAfter: float = 0.05e-3/60
    demandStepTime: float = 600.0

    @property
    def heater0(self):
        rho = water_density(40.0)
        q12 = self.q12max*self.u20
        return rho*self.cp*q12*(40.0-self.Tin) + self.UA*(40.0-self.Tamb)

def water_density(Tc):
    return 1000.0*(1.0-((Tc+288.9414)/(508929.2*(Tc+68.12963)))*(Tc-3.9863)**2)

def transfer_pump_flow(h1,h2,u2,p: Params):
    head = 1.0 + p.transferHeadGain1*(h1-p.h10)/p.H1 - p.transferHeadGain2*(h2-p.h20)/p.H2
    return p.q12max*np.clip(u2,0,1)*np.sqrt(max(head,0.05)) if h1>0 else 0.0

def flows(x,u,qd,p: Params):
    h1,h2,T = x
    u1,u2,valve,heater = u
    q1=p.q1max*np.clip(u1,0,1)
    q12=transfer_pump_flow(max(h1,0),max(h2,0),u2,p)
    qv=p.CdA*np.clip(valve,0,1)*np.sqrt(max(2*p.g*max(h2,0),0))
    return q1,q12,qv,max(qd,0.0)

def rhs(t,x,u,qd,p: Params):
    h1,h2,T2 = map(float,x)
    h1c=np.clip(h1,0,p.H1); h2c=np.clip(h2,0,p.H2); Tc=np.clip(T2,p.Tmin,p.Tmax)
    u1,u2,a,Ph=map(float,u)
    u1,u2,a,Ph=np.clip([u1,u2,a,Ph],[0,0,0,0],[1,1,1,p.heaterMax])
    q1,q12,qv,qd=flows([h1c,h2c,Tc],[u1,u2,a,Ph],qd,p)
    dh1=(q1-q12)/p.A1
    dh2=(q12-qv-qd)/p.A2
    if h1c<=0 and dh1<0: dh1=0
    if h1c>=p.H1 and dh1>0: dh1=0
    if h2c<=0 and dh2<0: dh2=0
    if h2c>=p.H2 and dh2>0: dh2=0
    V2=p.A2*max(h2c,p.heaterMinLevel)
    rho=water_density(Tc)
    if h2c<p.heaterMinLevel: Ph=0.0
    dT=(rho*p.cp*q12*(p.Tin-Tc)+Ph-p.UA*(Tc-p.Tamb))/(rho*p.cp*V2)
    if Tc<=p.Tmin and dT<0: dT=0
    if Tc>=p.Tmax and dT>0: dT=0
    return np.array([dh1,dh2,dT],dtype=float)

def rk4_step(t,x,u,qd,p: Params,dt):
    f=lambda tt,xx: rhs(tt,xx,u,qd,p)
    k1=f(t,x); k2=f(t+dt/2,x+dt*k1/2); k3=f(t+dt/2,x+dt*k2/2); k4=f(t+dt,x+dt*k3)
    xn=x+dt*(k1+2*k2+2*k3+k4)/6
    xn[0]=np.clip(xn[0],0,p.H1); xn[1]=np.clip(xn[1],0,p.H2); xn[2]=np.clip(xn[2],p.Tmin,p.Tmax)
    return xn

def simulate(config, params=None, matlab=None):
    """Deterministic fixed-step simulation. Returns arrays and engineering metrics."""
    p=params or Params()
    dt=float(config['dt']); tf=float(config['duration']); n=int(round(tf/dt))+1
    t=np.linspace(0,tf,n); x=np.zeros((n,3)); u=np.zeros((n,4)); qd=np.zeros(n)
    y=np.zeros((n,3)); xhat=np.full((n,3),np.nan)
    x[0]=np.array(config['initial'],float)
    mode=config['mode']; refs=np.tile(np.array(config['setpoints'],float),(n,1))
    step_time=float(config.get('setpoint_step_time',tf+1))
    step_state=int(config.get('setpoint_step_state',1))
    if config.get('experiment')=='Setpoint step':
        refs[t>=step_time,step_state]=float(config.get('step_value',refs[0,step_state]))
    demand_before=float(config.get('qd_before',p.qd0)); demand_after=float(config.get('qd_after',p.qd0))
    demand_time=float(config.get('demand_step_time',tf+1))
    fault_time=float(config.get('fault_time',tf+1)); fault_sensor=int(config.get('fault_sensor',1))
    fault_type=config.get('fault_type','Dropout')
    noise_std=np.array(config.get('noise_std',[0,0,0]),float)
    rng=np.random.default_rng(int(config.get('seed',2026)))
    integ=np.zeros(3); prev_e=np.zeros(3)
    u_manual=np.array(config.get('manual',[p.u10,p.u20,p.valve0,p.heater0]),float)
    kp=np.array(config.get('kp',[18,24,5]),float)
    ki=np.array(config.get('ki',[0.015,0.025,0.15]),float)
    kd=np.array(config.get('kd',[0,0,0]),float)
    valve_auto=bool(config.get('valve_auto',False))
    valve_ref=float(config.get('valve_command',p.valve0))
    # Stage 4/10 local linear observer matrices and operating point.
    obs=None
    if matlab:
        obs=matlab
    xhat[0]=x[0]
    observer_gain_cache={}
    for k in range(n-1):
        tk=t[k]; xx=x[k]
        qd[k]=demand_after if tk>=demand_time else demand_before
        if config.get('experiment')=='Demand step':
            qd[k]=demand_after if tk>=demand_time else demand_before
        if mode=='Manual':
            uk=u_manual.copy()
        else:
            e=refs[k]-xx
            integ=np.clip(integ+e*dt,[-2,-2,-80],[2,2,80])
            deriv=(e-prev_e)/dt if k else np.zeros(3)
            prev_e=e
            # Three independent loops: P1->h1, P2->h2, heater->T2.
            u1=p.u10+kp[0]*e[0]+ki[0]*integ[0]+kd[0]*deriv[0]
            u2=p.u20+kp[1]*e[1]+ki[1]*integ[1]+kd[1]*deriv[1]
            heater=p.heater0+kp[2]*e[2]+ki[2]*integ[2]+kd[2]*deriv[2]
            valve=valve_ref
            if valve_auto:
                # Optional outlet-valve trim; positive level error closes the valve.
                valve=valve_ref-3.0*e[1]
            uk=np.array([u1,u2,valve,heater])
        uk=np.clip(uk,[0,0,0,0],[1,1,1,p.heaterMax])
        if xx[1]<p.heaterMinLevel: uk[3]=0
        u[k]=uk
        x[k+1]=rk4_step(tk,xx,uk,qd[k],p,dt)
        # Sensor model and observer: linearized Stage 4 observer around nominal point.
        y[k]=xx+rng.normal(0,noise_std,3)
        if obs and mode!='Manual':
            A,B,E,L=obs['A'],obs['B'],obs['E'],obs['L']
            x0,u0,d0=obs['x0'],obs['u0'],obs['d0']
            ydev=y[k]-x0
            # Inject the selected sensor fault after fault_time.
            if tk>=fault_time:
                if fault_type=='Dropout': ydev[fault_sensor]=np.nan
                elif fault_type=='Bias': ydev[fault_sensor]+=float(config.get('fault_bias',0.02 if fault_sensor<2 else 5.0))
            available=np.isfinite(ydev)
            y[k]=x0+ydev
            Cm=np.eye(3)[available]
            if available.sum() and np.linalg.matrix_rank(np.vstack([Cm@np.linalg.matrix_power(A,j) for j in range(3)]))==3:
                # Recompute observer gain for remaining measurement channels.
                key=tuple(available.tolist())
                if key not in observer_gain_cache:
                    from scipy.signal import place_poles
                    observer_gain_cache[key]=place_poles(A.T,Cm.T,[-0.03,-0.025,-0.02]).gain_matrix.T
                Lm=observer_gain_cache[key]
                innovation=Cm@(np.nan_to_num(ydev)-np.nan_to_num(xhat[k]-x0))
                xhat[k+1]=xhat[k]+dt*(A@(xhat[k]-x0)+B@(uk-u0)+E*(qd[k]-d0)+Lm@innovation)
            elif obs:
                xhat[k+1]=xhat[k]
        else:
            xhat[k+1]=x[k+1]
    qd[-1]=qd[-2] if n>1 else demand_before; u[-1]=u[-2] if n>1 else u_manual
    y[-1]=x[-1]+rng.normal(0,noise_std,3)
    if np.isnan(xhat).any(): xhat[-1]=x[-1]
    e=refs-x
    ise=trapezoid(e**2,t,axis=0)
    return {'t':t,'x':x,'u':u,'y':y,'xhat':xhat,'ref':refs,'qd':qd,'error':e,
            'ise':ise,'final_error':e[-1],'max_level':np.max(x[:,:2],axis=0),
            'temperature_max':float(np.max(x[:,2])),'energy_Wh':float(trapezoid(u[:,3],t)/3600),
            'saturation_pct':float(np.mean((u<=1e-9)|(u>=np.array([1,1,1,p.heaterMax])-1e-9))*100),
            'params':asdict(p)}
