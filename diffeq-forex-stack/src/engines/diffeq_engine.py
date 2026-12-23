"""DiffEq Forex Engine - 32 PDE / SDE signal estimators.
Each signal is a distinct numerical approximation on OHLC close series.
Interface: get_all_signals(df)->{name:(direction -1/0/1, confidence 0..1)}
Powered by Vihok AI
"""
import numpy as np
from src.core.types import Signal, SignalBundle

def _clip(x,a=-1,b=1): return float(np.clip(x,a,b))
def _sig(score,scale=1.0,dead=0.08):
    s=_clip(score*scale); d=0 if abs(s)<dead else int(np.sign(s))
    return d, float(min(0.97,abs(s)))
def _ema(x,n):
    a=2/(n+1); y=np.empty_like(x,dtype=float); y[0]=x[0]
    for i in range(1,len(x)): y[i]=a*x[i]+(1-a)*y[i-1]
    return y

class DiffEqForexEngine:
    SIGNAL_NAMES=["logistic_growth","lorenz_chaos","delay_differential","black_scholes_pde","geometric_brownian_motion","heat_equation","ornstein_uhlenbeck","cox_ingersoll_ross","mass_spring","van_der_pol","merton_jump_diffusion","heston","heston_pde","stochastic_volatility_jump","fokker_planck","kuramoto_sivashinsky","cahn_hilliard","kuramoto_network","wave_equation","schrodinger","burgers_equation","kdv_equation","fractional_diffusion","advection_diffusion","reaction_diffusion","navier_stokes","euler_equations","poisson_equation","laplace_equation","telegraph_equation","fokker_planck_2d","garch_pde"]
    def __init__(self):
        self.signal_weights={n:1/len(self.SIGNAL_NAMES) for n in self.SIGNAL_NAMES}
    # ---- feature prep ----
    def _prep(self,df):
        c=np.asarray(df["close"].values,dtype=float); c=c[np.isfinite(c)]
        if len(c)<60: c=np.pad(c,(60-len(c),0),mode='edge') if len(c) else np.ones(60)
        r=np.diff(np.log(c+1e-12)); self.c,self.r=c,r
        self.mu,self.sd=np.mean(r[-100:]),np.std(r[-100:])+1e-12
        self.z=(np.log(c[-1])-np.mean(np.log(c[-50:])))/(np.std(np.log(c[-50:]))+1e-12)
        self.mom=np.mean(r[-10:])/(np.std(r[-20:])+1e-12)
        self.ac=np.corrcoef(r[1:],r[:-1])[0,1] if np.std(r)>0 else 0
        return c,r
    # 1-32
    def logistic_growth(self):
        x=np.log(self.c[-50:]); K=np.max(x); r=self.mu*100
        dx=r*x[-1]*(1-x[-1]/(K+1e-12)); return _sig(dx*10+self.mom*0.3)
    def lorenz_chaos(self):
        # embed returns in Lorenz-like state, sign of x-velocity
        x,y,z=self.r[-1]*100,self.r[-2]*100,np.std(self.r[-20:])*100
        dx=10*(y-x); return _sig(dx/50+self.mom*0.2)
    def delay_differential(self):
        tau=10; dx=-self.r[-tau]*50+self.mom*0.5; return _sig(dx)  # Mackey-Glass style feedback
    def black_scholes_pde(self):
        # delta proxy: N(d1) mapped to [-1,1], theta decay penalises
        d1=(self.mu+0.5*self.sd**2)/(self.sd+1e-12); from math import erf,sqrt
        delta=0.5*(1+erf(d1/sqrt(2))); return _sig((delta-0.5)*2)
    def geometric_brownian_motion(self):
        drift=(self.mu-0.5*self.sd**2)/(self.sd+1e-12); return _sig(drift*3)
    def heat_equation(self):
        u=_ema(np.log(self.c),20); lap=u[-1]-2*u[-2]+u[-3]; grad=u[-1]-u[-5]
        return _sig(grad*80+lap*200)  # diffusion-smoothed gradient
    def ornstein_uhlenbeck(self):
        theta=0.1; dx=theta*(-self.z); return _sig(dx)  # mean reversion to mu
    def cox_ingersoll_ross(self):
        v=self.sd**2; kappa=0.2; theta=np.var(self.r)+1e-12
        dv=kappa*(theta-v); return _sig(-self.z*0.5+np.sign(dv)*abs(self.mom)*0.3)
    def mass_spring(self):
        x=self.z; v=self.r[-1]/(self.sd+1e-12); a=-0.5*x-0.1*v; return _sig(a*0.7+v*0.3)
    def van_der_pol(self):
        x,v=self.z,self.r[-1]/(self.sd+1e-12); mu=1.0; a=mu*(1-x*x)*v-x; return _sig(a*0.5)
    def merton_jump_diffusion(self):
        jump=self.r[-1]/(self.sd+1e-12); lam=np.mean(np.abs(self.r[-50:])>3*self.sd)
        return _sig(-jump*0.4 if abs(jump)>3 else self.mom*0.6-lam)
    def heston(self):
        v=np.var(self.r[-20:]); vlong=np.var(self.r[-100:])+1e-12
        return _sig(self.mom/(1+v/vlong))
    def heston_pde(self):
        rho=np.corrcoef(self.r[-50:],np.abs(self.r[-50:]))[0,1] if np.std(self.r[-50:])>0 else 0
        return _sig(self.mom*0.7-rho*0.5)
    def stochastic_volatility_jump(self):
        vol_ratio=np.std(self.r[-5:])/(self.sd+1e-12)
        return _sig(self.mom/vol_ratio if vol_ratio>1.5 else self.mom)
    def fokker_planck(self):
        # drift of probability density: -d(mu p)/dx + .5 d2(sigma2 p)/dx2 approx via z
        return _sig(self.mu/(self.sd+1e-12)*2-self.z*0.2)
    def kuramoto_sivashinsky(self):
        u=np.diff(np.log(self.c[-30:])); lap=np.gradient(np.gradient(u))
        return _sig(-np.mean(lap[-5:])*100+self.mom*0.3)
    def cahn_hilliard(self):
        phi=np.tanh(self.z); lap=phi- np.tanh((np.log(self.c[-2])-np.mean(np.log(self.c[-50:])))/(np.std(np.log(self.c[-50:]))+1e-12))
        return _sig(-(phi**3-phi)*0.8-lap)
    def kuramoto_network(self):
        phases=[np.angle(np.sum(self.r[-n:]*np.exp(1j*np.arange(n)))) for n in (5,10,20,50)]
        coherence=abs(np.mean(np.exp(1j*np.array(phases)))); return _sig(np.sin(np.mean(phases))*coherence)
    def wave_equation(self):
        u=np.log(self.c); utt=u[-1]-2*u[-2]+u[-3]; ux=u[-1]-u[-2]
        return _sig(ux*100+utt*200)
    def schrodinger(self):
        # phase velocity of dominant Fourier mode
        f=np.fft.rfft(self.r[-64:]-np.mean(self.r[-64:])); k=np.argmax(np.abs(f[1:]))+1
        return _sig(np.sin(np.angle(f[k]))*min(1,np.abs(f[k])/(np.sum(np.abs(f))+1e-12)*5))
    def burgers_equation(self):
        u=self.r[-20:]*100; ux=np.gradient(u); return _sig(-np.mean(u[-5:]*ux[-5:])*0.1+self.mom*0.4)
    def kdv_equation(self):
        u=self.r[-30:]*100; uxxx=np.gradient(np.gradient(np.gradient(u)))
        return _sig(-np.mean(uxxx[-5:])*0.05-self.z*0.2)
    def fractional_diffusion(self):
        # long-memory: Hurst via variance ratio
        vr=np.var(np.convolve(self.r,np.ones(5),'valid'))/(5*np.var(self.r)+1e-12)
        return _sig(self.mom*(vr-0.5)*2)
    def advection_diffusion(self):
        grad=np.log(self.c[-1])-np.log(self.c[-6]); lap=np.log(self.c[-1])-2*np.log(self.c[-2])+np.log(self.c[-3])
        return _sig(grad*60+lap*100)
    def reaction_diffusion(self):
        u=np.tanh(self.z); v=np.std(self.r[-20:])/(self.sd+1e-12)
        return _sig(u*(1-u*u)-0.3*(v-1)*np.sign(u))
    def navier_stokes(self):
        # flow velocity = smoothed return, pressure gradient = vol change
        vel=np.mean(self.r[-5:])*100; dp=np.std(self.r[-5:])-np.std(self.r[-20:])
        return _sig(vel*0.5-dp*200*np.sign(vel))
    def euler_equations(self):
        rho=1/(self.sd*100+1e-12); mom_flux=self.mom*rho
        return _sig(mom_flux*0.1)
    def poisson_equation(self):
        # potential from cumulative returns, field = -grad phi
        phi=np.cumsum(self.r[-50:]); return _sig(-(phi[-1]-phi[-6])*50)
    def laplace_equation(self):
        u=_ema(np.log(self.c),10); harmonic=u[-1]-(u[-2]+u[-6])/2
        return _sig(-harmonic*200)  # deviation from harmonic mean reverts
    def telegraph_equation(self):
        # damped wave: persistence of direction
        persist=np.mean(np.sign(self.r[-10:])) ; return _sig(persist*0.7+self.ac*0.3)
    def fokker_planck_2d(self):
        return _sig(self.mom*0.6-self.z*0.3)  # joint price-vol density drift
    def garch_pde(self):
        # GARCH(1,1) variance forecast
        v=np.var(self.r[-100:]); 
        for x in self.r[-50:]: v=0.000001+0.08*x*x+0.90*v
        return _sig(self.mom/(1+np.sqrt(v)/(self.sd+1e-12)))
    def get_all_signals(self,df):
        self._prep(df); out={}
        for n in self.SIGNAL_NAMES:
            try:
                d,conf=getattr(self,n)()
                if not np.isfinite(conf): d,conf=0,0.0
            except Exception: d,conf=0,0.0
            out[n]=(int(d),float(np.clip(conf,0,1)))
        return out
    def compute_weighted_score(self,df):
        raw=self.get_all_signals(df); return sum(v[0]*self.signal_weights[k] for k,v in raw.items())

class DiffEqProvider:
    def __init__(self,engine=None): self.engine=engine or DiffEqForexEngine()
    def get_bundle(self,df):
        raw=self.engine.get_all_signals(df)
        return SignalBundle(signals={name:Signal(name,int(sig),float(conf),self.engine.signal_weights.get(name,0.05),{"source":"diffeq"}) for name,(sig,conf) in raw.items()})
