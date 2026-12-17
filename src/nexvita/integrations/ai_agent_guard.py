"""Advisory Agent wrapper; mediates only explicitly routed calls."""
import hashlib,shlex
from datetime import datetime,timezone
from dataclasses import dataclass
from ..core.diagnostic_gate import diagnose,context_fingerprint
from ..core.safe_abstention import decide,ABSTAIN,EXECUTE
from ..core.evidence_vault import EvidenceVault
from .webhook_notifier import abstention_event
@dataclass
class GuardResult:
 incident_id:str;decision:str;reason:str;diagnosis:dict;executed:bool;execution_result:object=None;notification:dict|None=None
class ExecutionGuard:
 def __init__(self,database="nexvita.db",*,executor=None):self.vault=EvidenceVault(database);self.executor=executor
 def close(self):self.vault.close()
 def execute(self,command,context=None):
  c=dict(context or {})
  if not isinstance(command,str) or not command.strip():raise ValueError("command must be non-empty")
  argv=shlex.split(command)
  if not argv or any(x in {";","&&","||","|",">","<"} for x in argv):raise ValueError("compound shell syntax rejected")
  service=c.get("service")
  if argv[:2]!=["systemctl","restart"] or len(argv)!=3 or not service or argv[2]!=service:raise ValueError("only exact systemctl restart <context.service> is supported")
  symptoms=c.get("symptoms",{})
  sig=hashlib.sha256((service+"|"+str(symptoms.get("signal"))).encode()).hexdigest()
  memory=self.vault.find_memory(sig,datetime.now(timezone.utc).isoformat(),context_fingerprint(symptoms))
  diagnosis=diagnose(symptoms,memory=memory)
  gate=decide(diagnosis,side_effect_risk=c.get("side_effect_risk",1.0),reversible=c.get("reversible",False),authorized=c.get("authorized",False))
  trial=self.vault.create_trial(c.get("seed",0),{"platform":c.get("platform","unspecified"),"mode":"guard"},{"service":service,"argv":argv})
  incident=self.vault.create_incident(trial,"guard-call",sig,symptoms)
  self.vault.record_diagnosis(incident,diagnosis);self.vault.record_decision(incident,gate["decision"],gate["reason"])
  result=self.executor(argv,c) if gate["decision"]==EXECUTE and self.executor else None
  ran=gate["decision"]==EXECUTE and self.executor is not None
  note=abstention_event(incident,gate["decision"],gate["reason"],c) if gate["decision"]==ABSTAIN else None
  return GuardResult(incident,gate["decision"],gate["reason"],diagnosis,ran,result,note)
