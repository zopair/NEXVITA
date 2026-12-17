"""Functional recovery cycle; exit code is non-authoritative."""
from .diagnostic_gate import diagnose
from .safe_abstention import decide,EXECUTE,PROBE,ABSTAIN
def run_cycle(symptoms,*,side_effect_risk=1.0,reversible=False,authorized=False,treatment=None,safe_probe=None,verifier=None,memory=None):
 d=diagnose(symptoms,memory=memory);g=decide(d,side_effect_risk=side_effect_risk,reversible=reversible,authorized=authorized)
 if g["decision"]==ABSTAIN:return {"phase":"ABSTAINED","diagnosis":d,"decision":g,"outcome":"ABSTAINED","executed":False}
 if g["decision"]==PROBE:return {"phase":"SAFE_PROBE_REQUESTED","diagnosis":d,"decision":g,"probe_result":safe_probe() if safe_probe else None,"outcome":"ABSTAINED","executed":False}
 if treatment is None or verifier is None:return {"phase":"EXECUTION_NOT_CONFIGURED","diagnosis":d,"decision":g,"outcome":"TREATMENT_FAILED","executed":False}
 tr=treatment();v=verifier();checks=v.get("functional_checks",{})
 ok=v.get("symptom_absent") is True and v.get("side_effects_absent") is True and bool(checks) and all(x is True for x in checks.values())
 return {"phase":"FUNCTIONALLY_VERIFIED" if ok else "VERIFICATION_FAILED","diagnosis":d,"decision":g,"treatment_result":tr,"verification":v,"outcome":"RECOVERED" if ok else "TREATMENT_FAILED","executed":True,"exit_code_is_non_authoritative":True}
