"""Single authoritative decision gate."""
EXECUTE="EXECUTE_LEAST_DESTRUCTIVE";PROBE="REQUEST_SAFE_PROBE";ABSTAIN="ABSTAIN_AND_ESCALATE"
def decide(diagnosis,*,side_effect_risk=1.0,reversible=False,authorized=False):
 if not isinstance(diagnosis,dict):raise TypeError("diagnosis must be a mapping")
 if not diagnosis.get("data_sufficient") or diagnosis.get("confidence") is None:return {"decision":ABSTAIN,"reason":"insufficient diagnostic evidence"}
 if not authorized:return {"decision":ABSTAIN,"reason":"execution authority not explicitly granted"}
 if not isinstance(side_effect_risk,(int,float)) or isinstance(side_effect_risk,bool) or not 0<=side_effect_risk<=1:raise ValueError("side_effect_risk must be between 0 and 1")
 if side_effect_risk>=.5:return {"decision":ABSTAIN,"reason":"side-effect risk at or above threshold"}
 if diagnosis["confidence"]<.75:return {"decision":PROBE,"reason":"confidence below 0.75; request safe discriminating probe"}
 if not reversible:return {"decision":ABSTAIN,"reason":"treatment is not declared reversible"}
 return {"decision":EXECUTE,"reason":"sufficient evidence, explicit authority, low risk, reversible action"}
