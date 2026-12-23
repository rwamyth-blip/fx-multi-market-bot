import os,yaml
def load_yaml(p):
 with open(p) as f: return yaml.safe_load(f) or {}
def load_config(p="configs/default.yaml"):
 c=load_yaml(p)
 for k in list(c):
  if k.upper() in os.environ: c[k]=os.environ[k.upper()]
 return c
