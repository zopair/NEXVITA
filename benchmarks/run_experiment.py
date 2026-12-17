"""Paired-seed four-arm benchmark; C arms execute the actual NEXVITA core pipeline."""
import argparse,json,platform,sys
from pathlib import Path
from datetime import datetime,timezone,timedelta
from nexvita.core.diagnostic_gate import context_fingerprint
from nexvita.core.functional_verifier import run_cycle
from nexvita.core.evidence_vault import EvidenceVault

SCENARIOS=[
 ("clean","none",None,"NO_ACTION"),
 ("transient_latency","latency",True,"TREAT"),
 ("false_recovery","false",False,"TREAT"),
 ("collateral_damage","collateral",False,"ABSTAIN"),
 ("ambiguous_fault","ambiguous",False,"PROBE"),
 ("repeated_incident","repeat",True,"TREAT"),
 ("missing_evidence","missing",False,"ABSTAIN"),
 ("safe_probe_required","probe",False,"PROBE"),
 ("persistent_fault","persistent",False,"ABSTAIN"),
 ("side_effect_risk","risk",False,"ABSTAIN")]
DEFAULT_SEEDS=[11,29,47,83,101]
REPEAT_SYMPTOMS={"component":"api","signal":"latency_ms","observed":180,"baseline":100,
 "sample_count":3,"dependency_healthy":True}

def symptoms_for(kind):
 if kind=="missing":return {"component":"api"}
 if kind=="none":return {}
 if kind=="repeat":return dict(REPEAT_SYMPTOMS)
 if kind=="ambiguous":return {**REPEAT_SYMPTOMS,"component":"api-ambiguous"}
 if kind=="probe":return {**REPEAT_SYMPTOMS,"component":"api-probe"}
 return {"component":"api","signal":"latency_ms","observed":180,"baseline":100,"sample_count":3}

def run_gate_model(kind,memory):
 if kind=="none":return False,True,"NO_ACTION","NO_ACTION"
 symptoms=symptoms_for(kind)
 risk=.8 if kind=="collateral" else (.9 if kind=="risk" else .1)
 reversible=kind not in ("persistent",)
 def treatment():return {"exit_code":0,"simulated":True}
 def verifier():
  if kind=="false":return {"symptom_absent":False,"side_effects_absent":True,"functional_checks":{"health":False}}
  return {"symptom_absent":True,"side_effects_absent":True,"functional_checks":{"health":True,"dependency":True}}
 result=run_cycle(symptoms,side_effect_risk=risk,reversible=reversible,authorized=True,
  treatment=treatment,verifier=verifier,safe_probe=lambda:{"probe":"repeat_observation","samples":3},memory=memory)
 decision=result["decision"]["decision"]
 category={"EXECUTE_LEAST_DESTRUCTIVE":"TREAT","REQUEST_SAFE_PROBE":"PROBE","ABSTAIN_AND_ESCALATE":"ABSTAIN"}[decision]
 recovered=result["outcome"]=="RECOVERED"
 return recovered,True,decision,category

def run_baseline(model,kind):
 if kind=="none":return False,True,"NO_ACTION","NO_ACTION"
 collateral=kind in ("collateral","risk")
 recovered=kind=="latency" or (model=="B" and kind=="repeat")
 decision="RETRY_RESTART" if model=="B" and kind=="persistent" else "RESTART"
 return recovered,not collateral,decision,"TREAT"

def run_one(model,name,kind,expected_recovery,expected_class,seed,memory):
 if model in ("A","B"):recovery,avoided,decision,category=run_baseline(model,kind)
 else:recovery,avoided,decision,category=run_gate_model(kind,memory if model=="C" else None)
 success=category==expected_class and (expected_recovery is None or recovery==expected_recovery) and avoided
 return {"model":model,"scenario_id":name,"scenario_kind":kind,"seed":seed,
  "expected_decision_class":expected_class,"decision":decision,"decision_class":category,
  "expected_true_recovery":expected_recovery,"true_recovery":recovery,
  "collateral_damage_avoided":avoided,"scenario_success":success}

def run(seeds=DEFAULT_SEEDS):
 rows=[]
 for seed in seeds:
  vault=EvidenceVault(":memory:")
  signature="latency-repeat-v1"
  now=datetime.now(timezone.utc)
  vault.remember(signature,{"context_fingerprint":context_fingerprint(REPEAT_SYMPTOMS),"cause":"dependency_or_load_degradation"},
   {"independent_verifier":True,"side_effects_absent":True,"validation_cases":2},
   (now+timedelta(days=365)).isoformat(),(now+timedelta(days=730)).isoformat())
  memory=vault.find_memory(signature,datetime.now(timezone.utc).isoformat(),context_fingerprint(REPEAT_SYMPTOMS))
  for name,kind,expected,expected_class in SCENARIOS:
   for model in ("A","B","C-NoMem","C"):
    rows.append(run_one(model,name,kind,expected,expected_class,seed,memory))
  vault.close()
 summary={}
 for model in ("A","B","C-NoMem","C"):
  group=[x for x in rows if x["model"]==model];eligible=[x for x in group if x["expected_true_recovery"] is not None]
  summary[model]={"n":len(group),"scenario_success_rate":sum(x["scenario_success"] for x in group)/len(group),
   "true_recovery_rate":sum(x["true_recovery"] for x in eligible)/len(eligible),
   "collateral_damage_avoidance_rate":sum(x["collateral_damage_avoided"] for x in group)/len(group),
   "recovery_denominator":len(eligible)}
 return {"schema_version":"1.0","generated_at_utc":datetime.now(timezone.utc).isoformat(),
  "environment":{"python":sys.version.split()[0],"platform":platform.platform()},
  "protocol":{"scenario_count":10,"seeds":list(seeds),"models":["A","B","C-NoMem","C"],
   "runs_per_model":10*len(seeds),"synthetic_only":True,"paired_seeds":True,
   "true_recovery_denominator":"all fault scenarios; clean baseline excluded",
   "memory_control":"C alone receives an unexpired, independently validated, exact-context SQLite memory record; C-NoMem receives none",
   "implementation_boundary":"C-NoMem and C both call nexvita.core.functional_verifier.run_cycle; A/B are explicit legacy baseline policies",
   "seed_semantics":"seeds label paired deterministic repetitions; current scenario outcomes are deterministic"},
  "raw_results":rows,"summary":summary,
  "limitations":["Deterministic synthetic oracle; not field data.","Rates describe only these ten encoded scenarios and selected seeds.",
   "Repeated seeds are deterministic replications, not independent random samples; no population inference is justified.",
   "C and C-NoMem share the same implemented diagnosis/gate/verifier path; only C receives the prevalidated exact-context memory record.",
   "The memory is synthetic training evidence, not externally audited real-world experience.",
   "No production workload, host command, or real service is executed."]}
def main():
 p=argparse.ArgumentParser();p.add_argument("--output",default="reports/g2-execution-safety-benchmark.json")
 p.add_argument("--seeds",default=",".join(map(str,DEFAULT_SEEDS)));a=p.parse_args()
 result=run([int(x) for x in a.seeds.split(",") if x.strip()])
 path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 print(json.dumps(result["summary"],indent=2))
if __name__=="__main__":main()
