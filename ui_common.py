from pathlib import Path
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.io import loadmat
from core.plant import Params, simulate

ROOT=Path(__file__).resolve().parent
MAT_PATH=ROOT/'data'/'stage10_integrated_results.mat'

@st.cache_resource
def load_matlab_reference():
    if not MAT_PATH.exists(): return None
    raw=loadmat(MAT_PATH,simplify_cells=True)
    ss=raw.get('ss',{})
    ob=raw.get('observers',{})
    if not isinstance(ss,dict) or not isinstance(ob,dict): return None
    return {k:np.asarray(ss[k],dtype=float) for k in ['A','B','E','C','x0','u0']} | {
        'd0':float(ss['d0']), 'L':np.asarray(ob['L'],dtype=float),
        'Kpp':np.asarray(raw.get('Kpp'),dtype=float),
        'Klqr':np.asarray(raw.get('Klqr'),dtype=float),
        'Kx':np.asarray(raw.get('Kx'),dtype=float),
        'Ki':np.asarray(raw.get('Ki'),dtype=float).reshape(-1)}

def defaults():
    p=Params()
    return {'mode':'PID','experiment':'Normal operation','duration':900.0,'dt':0.5,
            'initial':[0.20,0.20,40.0],'setpoints':[0.20,0.20,40.0],
            'manual':[p.u10,p.u20,p.valve0,p.heater0],
            'kp':[18.0,24.0,5.0],'ki':[0.015,0.025,0.15],'kd':[0.0,0.0,0.0],
            'valve_command':p.valve0,'valve_auto':False,
            'qd_before':p.qd0,'qd_after':p.qd0,'demand_step_time':3601.0,
            'setpoint_step_time':300.0,'setpoint_step_state':1,'step_value':0.22,
            'fault_time':300.0,'fault_sensor':1,'fault_type':'Dropout','fault_bias':0.02,
            'noise_std':[0.0002,0.0002,0.05],'seed':2026}

def run_and_store(cfg):
    with st.spinner('Running nonlinear plant simulation...'):
        plant_params=Params(**cfg.get('plant_params',{}))
        st.session_state['simulation']=simulate(cfg,plant_params,load_matlab_reference())
        st.session_state['simulation_config']=cfg.copy()
    st.success('Simulation completed. Results are now available in Analytics.')

def tank_figure(result, speed=1.0):
    """Animated two-tank level view with in-chart play, pause and time scrubber."""
    x=result['x']; t=result['t']; hmax=[result['params']['H1'],result['params']['H2']]
    n=len(t); ids=np.unique(np.linspace(0,n-1,min(n,100),dtype=int))
    fig=go.Figure()
    fig.add_trace(go.Bar(x=[0,2.2],y=[x[0,0],x[0,1]],base=[0,0],width=.82,
        marker_color=['#4C9BE8','#23A58B'],name='Water level',showlegend=False,
        customdata=[hmax[0],hmax[1]],hovertemplate='%{x}<br>Level: %{y:.3f} m<extra></extra>'))
    # Static tank boundaries and process annotations.
    for i,left in enumerate([-.41,1.79]):
        fig.add_shape(type='rect',x0=left,y0=0,x1=left+.82,y1=hmax[i],
            line=dict(color='#6b7280',width=3),fillcolor='rgba(0,0,0,0)')
    fig.add_annotation(x=0,y=hmax[0]+.035,text='Tank 1',showarrow=False)
    fig.add_annotation(x=2.2,y=hmax[1]+.035,text='Tank 2',showarrow=False)
    fig.add_annotation(x=1.1,y=max(hmax)*.65,text='Pump 2',showarrow=False)
    fig.add_annotation(x=3.0,y=max(hmax)*.40,text='Outlet + demand',showarrow=False)
    fig.add_annotation(x=2.2,y=max(hmax)+.10,text=f'Tank 2 temperature: {x[0,2]:.2f} °C',
        name='temperature',showarrow=False)
    frames=[]
    for j in ids:
        frames.append(go.Frame(name=str(int(j)),data=[go.Bar(y=[x[j,0],x[j,1]])],
            layout=go.Layout(annotations=[
                dict(x=0,y=hmax[0]+.035,text=f"Tank 1: {x[j,0]:.3f} m",showarrow=False),
                dict(x=2.2,y=hmax[1]+.035,text=f"Tank 2: {x[j,1]:.3f} m",showarrow=False),
                dict(x=1.1,y=max(hmax)*.65,text='Pump 2',showarrow=False),
                dict(x=3.0,y=max(hmax)*.40,text='Outlet + demand',showarrow=False),
                dict(x=2.2,y=max(hmax)+.10,text=f"Tank 2 temperature: {x[j,2]:.2f} °C",showarrow=False)
            ])))
    fig.frames=frames
    frame_ms=int(100/max(float(speed),.25))
    fig.update_layout(height=390,margin=dict(l=10,r=10,t=55,b=10),
        xaxis=dict(visible=False,range=[-.8,3.8]),
        yaxis=dict(visible=False,range=[0,max(hmax)*1.28]),
        updatemenus=[dict(type='buttons',direction='left',x=0.0,y=1.16,
            buttons=[
                dict(label='▶ Play',method='animate',args=[None,{'frame':{'duration':frame_ms,'redraw':True},
                    'fromcurrent':True,'transition':{'duration':0}}]),
                dict(label='Ⅱ Pause',method='animate',args=[[None],{'mode':'immediate',
                    'frame':{'duration':0,'redraw':False},'transition':{'duration':0}}]),
                dict(label='↺ Reset',method='animate',args=[[str(int(ids[0]))],{'mode':'immediate',
                    'frame':{'duration':0,'redraw':True},'transition':{'duration':0}}])
            ])],
        sliders=[dict(active=0,x=0.0,y=-.02,len=1,
            steps=[dict(method='animate',args=[[str(int(j))],{'mode':'immediate',
                'frame':{'duration':0,'redraw':True},'transition':{'duration':0}}],
                label=f'{t[j]:.0f}s') for j in ids])])
    return fig

def trends_figure(r):
    t=r['t']
    fig=make_subplots(rows=3,cols=1,shared_xaxes=True,vertical_spacing=.08,
        subplot_titles=('Tank levels','Tank 2 temperature','Actuator commands'))
    for j,name in enumerate(['Tank 1','Tank 2']):
        fig.add_trace(go.Scatter(x=t,y=r['x'][:,j],name=name),row=1,col=1)
        fig.add_trace(go.Scatter(x=t,y=r['ref'][:,j],name=f'{name} reference',line=dict(dash='dash')),row=1,col=1)
    fig.add_trace(go.Scatter(x=t,y=r['x'][:,2],name='T2 actual'),row=2,col=1)
    fig.add_trace(go.Scatter(x=t,y=r['ref'][:,2],name='T2 reference',line=dict(dash='dash')),row=2,col=1)
    for j,name in enumerate(['Pump 1','Pump 2','Outlet valve','Heater (W)']):
        fig.add_trace(go.Scatter(x=t,y=r['u'][:,j],name=name),row=3,col=1)
    fig.update_yaxes(title_text='Level (m)',row=1,col=1)
    fig.update_yaxes(title_text='°C',row=2,col=1)
    fig.update_yaxes(title_text='Command / W',row=3,col=1)
    fig.update_xaxes(title_text='Time (s)',row=3,col=1)
    fig.update_layout(height=780,hovermode='x unified',legend=dict(orientation='h',y=-.12))
    return fig

def show_metrics(r):
    c=st.columns(4)
    c[0].metric('Final Tank 1',f"{r['x'][-1,0]:.3f} m")
    c[1].metric('Final Tank 2',f"{r['x'][-1,1]:.3f} m")
    c[2].metric('Final temperature',f"{r['x'][-1,2]:.2f} °C")
    c[3].metric('Heater energy',f"{r['energy_Wh']:.2f} Wh")
    c=st.columns(4)
    c[0].metric('ISE — Tank 1',f"{r['ise'][0]:.4g}")
    c[1].metric('ISE — Tank 2',f"{r['ise'][1]:.4g}")
    c[2].metric('ISE — Temperature',f"{r['ise'][2]:.4g}")
    c[3].metric('Actuator boundary time',f"{r['saturation_pct']:.1f}%")

def download_results(r):
    import pandas as pd
    df=pd.DataFrame({'time_s':r['t'],'h1_m':r['x'][:,0],'h2_m':r['x'][:,1],
        'T2_C':r['x'][:,2],'h1_ref_m':r['ref'][:,0],'h2_ref_m':r['ref'][:,1],
        'T2_ref_C':r['ref'][:,2],'pump1':r['u'][:,0],'pump2':r['u'][:,1],
        'valve':r['u'][:,2],'heater_W':r['u'][:,3],'demand_m3_s':r['qd']})
    st.download_button('Download simulation CSV',df.to_csv(index=False).encode(),file_name='stage11_simulation.csv',mime='text/csv')


def observer_figure(r):
    t=r['t']; fig=make_subplots(rows=3,cols=1,shared_xaxes=True,vertical_spacing=.08,
        subplot_titles=('Tank 1 level — actual / estimated / measured',
                        'Tank 2 level — actual / estimated / measured',
                        'Tank 2 temperature — actual / estimated / measured'))
    labels=['Tank 1','Tank 2','Temperature']
    units=['m','m','°C']
    for j in range(3):
        fig.add_trace(go.Scatter(x=t,y=r['x'][:,j],name=f'{labels[j]} actual'),row=j+1,col=1)
        fig.add_trace(go.Scatter(x=t,y=r['xhat'][:,j],name=f'{labels[j]} observer estimate',line=dict(dash='dash')),row=j+1,col=1)
        fig.add_trace(go.Scatter(x=t,y=r['y'][:,j],name=f'{labels[j]} sensor',mode='markers',marker=dict(size=2)),row=j+1,col=1)
        fig.update_yaxes(title_text=units[j],row=j+1,col=1)
    fig.update_xaxes(title_text='Time (s)',row=3,col=1)
    fig.update_layout(height=780,hovermode='x unified',legend=dict(orientation='h',y=-.12))
    return fig
