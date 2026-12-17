import json,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from nexvita.core.diagnostic_gate import diagnose,context_fingerprint
from nexvita.core.safe_abstention import decide,EXECUTE,PROBE,ABSTAIN
from nexvita.core.functional_verifier import run_cycle
from nexvita.core.evidence_vault import EvidenceVault
from nexvita.integrations.ai_agent_guard import ExecutionGuard
from nexvita import ExecutionGuard as PublicExecutionGuard
from nexvita.integrations.webhook_notifier import abstention_event,to_json
from benchmarks.run_experiment import run
class TestGate(unittest.TestCase):
 def setUp(self):self.sym={"component":"api","signal":"latency_ms","observed":200,"baseline":100,"sample_count":3};self.d=diagnose(self.sym)
 def test_missing_fields_no_confidence(self):self.assertIsNone(diagnose({"component":"api"})["confidence"])
 def test_evidence_score(self):self.assertEqual(diagnose({**self.sym,"dependency_healthy":True})["confidence"],.5)
 def test_risk_abstains(self):self.assertEqual(decide(self.d,side_effect_risk=.8,reversible=True,authorized=True)["decision"],ABSTAIN)
 def test_authority_required(self):self.assertEqual(decide(self.d,side_effect_risk=.1,reversible=True)["decision"],ABSTAIN)
 def test_gate_allows_reversible_low_risk(self):self.assertEqual(decide(self.d,side_effect_risk=.1,reversible=True,authorized=True)["decision"],EXECUTE)
 def test_probe_low_confidence(self):
  d=diagnose({**self.sym,"dependency_healthy":True});self.assertEqual(decide(d,side_effect_risk=.1,reversible=True,authorized=True)["decision"],PROBE)
 def test_validated_memory_changes_only_exact_repeat_context(self):
  with tempfile.TemporaryDirectory() as t:
   v=EvidenceVault(Path(t)/"memory-gate.db")
   repeat={"component":"api","signal":"latency_ms","observed":180,"baseline":100,"sample_count":3,"dependency_healthy":True}
   now=datetime.now(timezone.utc)
   v.remember("repeat-sig",{"context_fingerprint":context_fingerprint(repeat),"cause":"known_latency_fault"},
    {"independent_verifier":True,"side_effects_absent":True,"validation_cases":2},
    (now+timedelta(days=30)).isoformat(),(now+timedelta(days=60)).isoformat())
   memory=v.find_memory("repeat-sig",datetime.now(timezone.utc).isoformat(),context_fingerprint(repeat))
   with_memory=run_cycle(repeat,side_effect_risk=.1,reversible=True,authorized=True,
    treatment=lambda:{"exit_code":0},verifier=lambda:{"symptom_absent":True,"side_effects_absent":True,"functional_checks":{"health":True}},memory=memory)
   without_memory=run_cycle(repeat,side_effect_risk=.1,reversible=True,authorized=True,
    treatment=lambda:{"exit_code":0},verifier=lambda:{"symptom_absent":True,"side_effects_absent":True,"functional_checks":{"health":True}})
   self.assertEqual(with_memory["outcome"],"RECOVERED")
   self.assertEqual(without_memory["decision"]["decision"],PROBE)
   v.close()
 def test_exit_zero_not_recovery(self):
  r=run_cycle(self.sym,side_effect_risk=.1,reversible=True,authorized=True,treatment=lambda:{"exit_code":0},verifier=lambda:{"symptom_absent":False,"side_effects_absent":True,"functional_checks":{"health":False}})
  self.assertEqual(r["outcome"],"TREATMENT_FAILED")
 def test_functional_verification(self):
  r=run_cycle(self.sym,side_effect_risk=.1,reversible=True,authorized=True,treatment=lambda:{"exit_code":1},verifier=lambda:{"symptom_absent":True,"side_effects_absent":True,"functional_checks":{"health":True}})
  self.assertEqual(r["outcome"],"RECOVERED")
 def test_sql_trial_incident_and_chain(self):
  with tempfile.TemporaryDirectory() as t:
   v=EvidenceVault(Path(t)/"x.db");tid=v.create_trial(4,{},{});iid=v.create_incident(tid,"s","sig",{})
   self.assertNotEqual(tid,iid);self.assertEqual(v.connection.execute("select trial_id from incidents").fetchone()[0],tid);self.assertTrue(v.verify_chain());v.close()
 def test_recovery_rejects_side_effect(self):
  with tempfile.TemporaryDirectory() as t:
   v=EvidenceVault(Path(t)/"x.db");tid=v.create_trial(1,{},{});iid=v.create_incident(tid,"s","sig",{})
   with self.assertRaises(ValueError):v.record_verification(iid,"RECOVERED",True,False,{"health":True})
   v.close()
 def test_public_package_import_and_explicit_executor(self):
  with tempfile.TemporaryDirectory() as t:
   calls=[]
   g=PublicExecutionGuard(Path(t)/"public.db",executor=lambda argv,ctx:calls.append((argv,ctx)) or {"exit_code":0})
   r=g.execute("systemctl restart api",{"service":"api","symptoms":self.sym,"authorized":True,"reversible":True,"side_effect_risk":.1})
   self.assertTrue(r.executed)
   self.assertEqual(calls[0][0],["systemctl","restart","api"])
   g.close()
 def test_guard_advisory(self):
  with tempfile.TemporaryDirectory() as t:
   g=ExecutionGuard(Path(t)/"x.db");r=g.execute("systemctl restart api",{"service":"api","symptoms":self.sym,"authorized":True,"reversible":True,"side_effect_risk":.1})
   self.assertEqual(r.decision,EXECUTE);self.assertFalse(r.executed);g.close()
 def test_guard_rejects_shell_chain(self):
  with tempfile.TemporaryDirectory() as t:
   g=ExecutionGuard(Path(t)/"x.db")
   with self.assertRaises(ValueError):g.execute("systemctl restart api && whoami",{"service":"api"})
   g.close()
 def test_json_abstention(self):self.assertEqual(json.loads(to_json(abstention_event("i",ABSTAIN,"risk")))["decision"],ABSTAIN)
 def test_four_arms_paired_seeds(self):
  r=run([3,9]);self.assertEqual(len(r["raw_results"]),80);self.assertGreater(r["summary"]["C"]["true_recovery_rate"],r["summary"]["C-NoMem"]["true_recovery_rate"])

 def test_unvalidated_memory_is_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   v=EvidenceVault(Path(t)/"bad-memory.db")
   with self.assertRaises(ValueError):
    v.remember("sig",{"context_fingerprint":"ctx"},{"validation_cases":1},
               "2027-01-01T00:00:00+00:00","2028-01-01T00:00:00+00:00")
   v.close()

if __name__=="__main__":unittest.main()


class TestMemoryLifecycle(unittest.TestCase):
 def test_exact_context_and_expiry_are_required(self):
  with tempfile.TemporaryDirectory() as t:
   v=EvidenceVault(Path(t)/"memory.db")
   v.remember("sig",{"context_fingerprint":"ctx-a"},{"independent_verifier":True,"side_effects_absent":True,"validation_cases":2},
              "2027-01-01T00:00:00+00:00","2028-01-01T00:00:00+00:00")
   self.assertIsNotNone(v.find_memory("sig","2026-12-17T23:59:59+00:00","ctx-a"))
   self.assertIsNone(v.find_memory("sig","2026-12-17T23:59:59+00:00","ctx-b"))
   self.assertIsNone(v.find_memory("sig","2028-01-02T00:00:00+00:00","ctx-a"))
   v.close()

 def test_diagnosis_rejects_expired_memory_even_if_passed_directly(self):
  symptoms={"component":"api","signal":"latency_ms","observed":180,"baseline":100,"sample_count":3,"dependency_healthy":True}
  stale={"validated":1,"revoked_at_utc":None,"created_at_utc":"2020-01-01T00:00:00+00:00",
   "review_after_utc":"2021-01-01T00:00:00+00:00","expires_at_utc":"2022-01-01T00:00:00+00:00",
   "lesson_json":json.dumps({"context_fingerprint":context_fingerprint(symptoms)}),
   "evidence_json":json.dumps({"validation_cases":3})}
  self.assertFalse(diagnose(symptoms,memory=stale)["memory_match"])
