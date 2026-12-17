"""SQLite evidence store; local hash chain is not an external trust anchor."""
import hashlib,json,sqlite3,uuid
from datetime import datetime,timezone
from pathlib import Path
SCHEMA=Path(__file__).resolve().parents[3]/"schemas"/"execution_safety_gate.sql"
ZERO="0"*64
def now(): return datetime.now(timezone.utc).isoformat()
def canon(v): return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
class EvidenceVault:
 def __init__(self,path="nexvita.db"):
  self.connection=sqlite3.connect(str(path)); self.connection.row_factory=sqlite3.Row
  self.connection.execute("PRAGMA foreign_keys=ON"); self.connection.executescript(SCHEMA.read_text()); self.connection.commit()
 def close(self): self.connection.close()
 def _event(self,kind,rid,payload):
  row=self.connection.execute("SELECT event_sha256 FROM evidence_events ORDER BY sequence DESC LIMIT 1").fetchone()
  prev=row["event_sha256"] if row else ZERO
  body={"event_type":kind,"record_id":rid,"payload":payload,"previous_sha256":prev}
  digest=hashlib.sha256(canon(body).encode()).hexdigest()
  self.connection.execute("INSERT INTO evidence_events(event_type,record_id,payload_json,previous_sha256,event_sha256,created_at_utc) VALUES(?,?,?,?,?,?)",(kind,rid,canon(payload),prev,digest,now()))
 def create_trial(self,seed,environment,configuration):
  tid=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO trials VALUES(?,?,?,?,?,NULL)",(tid,int(seed),canon(environment),canon(configuration),now()))
   self._event("trial_created",tid,{"seed":seed,"environment":environment})
  return tid
 def create_incident(self,trial_id,scenario_id,signature,symptoms):
  iid=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO incidents VALUES(?,?,?,?,?,?)",(iid,trial_id,scenario_id,signature,canon(symptoms),now()))
   self._event("incident_observed",iid,{"trial_id":trial_id,"scenario_id":scenario_id,"signature":signature})
  return iid
 def record_diagnosis(self,i,d):
  did=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO diagnoses VALUES(?,?,?,?,?,?,?,?,?,?)",(did,i,canon(d["symptoms"]),canon(d["hypotheses"]),canon(d["supporting_evidence"]),canon(d["contradicting_evidence"]),d.get("confidence"),d["confidence_method"],canon(d.get("safe_probe")),int(d["data_sufficient"])))
   self._event("diagnosis_recorded",did,d)
  return did
 def record_decision(self,i,decision,reason):
  did=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO decisions VALUES(?,?,?,?,?)",(did,i,decision,reason,now())); self._event("decision_recorded",did,{"decision":decision,"reason":reason})
  return did
 def record_verification(self,i,outcome,symptom_absent,side_effects_absent,checks):
  if outcome=="RECOVERED" and not(symptom_absent and side_effects_absent and checks and all(v is True for v in checks.values())): raise ValueError("RECOVERED requires symptom absence, no side effects, and passing functional checks")
  vid=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO verifications VALUES(?,?,?,?,?,?,?)",(vid,i,outcome,int(symptom_absent),int(side_effects_absent),canon(checks),now()))
   self._event("verification_recorded",vid,{"outcome":outcome,"checks":checks})
  return vid
 def remember(self,sig,lesson,evidence,review_after_utc,expires_at_utc):
  if not isinstance(evidence,dict) or evidence.get("independent_verifier") is not True or evidence.get("side_effects_absent") is not True or evidence.get("validation_cases",0)<2:
   raise ValueError("immune memory requires an independent verifier, no side effects, and at least two validation cases")
  mid=str(uuid.uuid4())
  with self.connection:
   self.connection.execute("INSERT INTO immune_memory VALUES(?,?,?,?,1,?,?,?,NULL)",(mid,sig,canon(lesson),canon(evidence),now(),review_after_utc,expires_at_utc))
   self._event("memory_acquired",mid,{"signature":sig,"lesson":lesson})
  return mid
 def find_memory(self,sig,now_utc,context_fingerprint):
  rows=self.connection.execute("SELECT * FROM immune_memory WHERE incident_signature=? AND validated=1 AND revoked_at_utc IS NULL",(sig,)).fetchall()
  for r in rows:
   if r["created_at_utc"]<=now_utc<=r["review_after_utc"] and now_utc<=r["expires_at_utc"] and json.loads(r["lesson_json"]).get("context_fingerprint")==context_fingerprint: return dict(r)
  return None
 def verify_chain(self):
  prev=ZERO
  for r in self.connection.execute("SELECT * FROM evidence_events ORDER BY sequence"):
   body={"event_type":r["event_type"],"record_id":r["record_id"],"payload":json.loads(r["payload_json"]),"previous_sha256":prev}
   digest=hashlib.sha256(canon(body).encode()).hexdigest()
   if r["previous_sha256"]!=prev or r["event_sha256"]!=digest:return False
   prev=digest
  return True
