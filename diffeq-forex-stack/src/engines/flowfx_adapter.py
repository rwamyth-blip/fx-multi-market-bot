from src.core.types import Signal,SignalBundle
class FlowFXAdapter:
 """Placeholder for FLowFX Navier-Stokes flow signal."""
 def get_bundle(self,df):
  c=df["close"].values; v=(c[-1]-c[-10])/c[-10] if len(c)>10 else 0
  return SignalBundle({"navier_stokes_flow":Signal("navier_stokes_flow",int(v>0)-int(v<0),min(1,abs(v)*100),0.1,{"source":"flowfx"})})
