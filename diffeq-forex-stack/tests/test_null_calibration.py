import numpy as np
from src.validation.null_calibration import bh_fdr
def test_bh():
 q=bh_fdr([0.001,0.5,0.9]); assert q[0]<0.01 and q[2]<=1
