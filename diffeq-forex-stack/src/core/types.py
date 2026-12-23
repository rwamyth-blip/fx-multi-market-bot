from dataclasses import dataclass,field
from typing import Dict,Optional
import pandas as pd
@dataclass
class Signal:
 name:str; direction:int; confidence:float; weight:float=1.0; meta:Dict=field(default_factory=dict)
@dataclass
class SignalBundle:
 signals:Dict[str,Signal]; regime:str="unknown"; timestamp:Optional[pd.Timestamp]=None
@dataclass
class Decision:
 action:str; score:float; confidence:float; size:float=0.0; reasons:Dict=field(default_factory=dict)
@dataclass
class Regime:
 name:str="unknown"; trend:float=0.0; vol_ratio:float=1.0; autocorr:float=0.0
