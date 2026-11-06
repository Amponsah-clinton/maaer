"""Independent quantum-network simulator availability gate.

A successful import is not validation. Never treat this availability check
as an executed SeQUeNCe network experiment.
"""
import importlib.util,json
from pathlib import Path

present=importlib.util.find_spec('sequence') is not None
result={'sequence_installed':present,'network_model_executed':False,
 'status':'NOT_VALIDATED','reason':'SeQUeNCe network topology/model must be independently configured, run and compared.'}
Path('validation').mkdir(exist_ok=True)
Path('validation/sequence_status.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
