"""Deterministic differential diagnosis with optional validated memory evidence."""
import hashlib,json
from datetime import datetime,timezone

def context_fingerprint(symptoms):
    encoded=json.dumps(symptoms,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()

def diagnose(symptoms,memory=None):
    if not isinstance(symptoms,dict):raise TypeError("symptoms must be a JSON object")
    missing=sorted({"component","signal","observed","baseline"}-symptoms.keys())
    if missing:
        return {"symptoms":symptoms,"hypotheses":[],"supporting_evidence":[],"contradicting_evidence":[],
          "confidence":None,"confidence_method":"not_computable:missing_fields="+",".join(missing),
          "safe_probe":{"kind":"collect_missing_fields","fields":missing},"data_sufficient":False,
          "memory_match":False,"memory_validation_cases":0}
    o,b=symptoms["observed"],symptoms["baseline"]
    if any(not isinstance(x,(int,float)) or isinstance(x,bool) for x in (o,b)):raise ValueError("observed and baseline must be numeric")
    support=[];contradict=[];hypotheses=[]
    if symptoms["signal"]=="latency_ms" and b>0 and o>b*1.5:
        support.append("latency > 1.5x baseline");hypotheses.append({"cause":"dependency_or_load_degradation","score":1})
    elif symptoms["signal"]=="error_rate" and o>b:
        support.append("error rate above baseline");hypotheses.append({"cause":"application_error_regression","score":1})
    elif symptoms["signal"]=="availability" and o<b:
        support.append("availability below baseline");hypotheses.append({"cause":"service_unavailable","score":1})
    else:contradict.append("measurement does not match a configured fault rule")
    if symptoms.get("recent_deploy") is True:support.append("recent deployment association");hypotheses.append({"cause":"deployment_regression","score":1})
    if symptoms.get("dependency_healthy") is True:contradict.append("dependency health probe passed")
    if symptoms.get("sample_count",0)<2:contradict.append("fewer than two observations")
    memory_match=False;memory_cases=0
    if memory and memory.get("validated")==1 and memory.get("revoked_at_utc") is None:
        now=datetime.now(timezone.utc).isoformat()
        active=memory.get("created_at_utc","")<=now<=memory.get("review_after_utc","") and now<=memory.get("expires_at_utc","")
        lesson=json.loads(memory["lesson_json"]);evidence=json.loads(memory["evidence_json"])
        memory_match=active and lesson.get("context_fingerprint")==context_fingerprint(symptoms)
        memory_cases=evidence.get("validation_cases",0) if memory_match else 0
        if memory_match and memory_cases>=2:
            support.append("validated memory matches exact current symptom context")
            hypotheses.append({"cause":lesson.get("cause","previously_validated_incident_signature"),"source":"immune_memory"})
    observed_support_count=len(support)-(1 if memory_match and memory_cases>=2 else 0)
    weighted_support=observed_support_count+(memory_cases if memory_match and memory_cases>=2 else 0)
    confidence=round(weighted_support/(weighted_support+len(contradict)),4) if weighted_support else 0.0
    return {"symptoms":symptoms,"hypotheses":hypotheses,"supporting_evidence":support,
      "contradicting_evidence":contradict,"confidence":confidence,
      "confidence_method":"(observed_support_count + validated_memory_case_count) / (observed_support_count + validated_memory_case_count + contradiction_count); deterministic weighted heuristic, not calibrated probability",
      "safe_probe":{"kind":"repeat_observation","minimum_samples":3,"compare_with_baseline":True},
      "data_sufficient":bool(support) and symptoms.get("sample_count",0)>=2,
      "memory_match":memory_match and memory_cases>=2,"memory_validation_cases":memory_cases}
