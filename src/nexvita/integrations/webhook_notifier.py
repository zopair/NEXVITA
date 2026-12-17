"""JSON event serializer only; no network calls."""
import json
from datetime import datetime,timezone
def abstention_event(incident_id,decision,reason,context=None):
 if decision!="ABSTAIN_AND_ESCALATE":raise ValueError("only abstentions may be notified")
 return {"schema_version":"1.0","event_type":"nexvita.execution.abstained","incident_id":incident_id,"decision":decision,"reason":reason,"context":context or {},"occurred_at_utc":datetime.now(timezone.utc).isoformat()}
def to_json(event):return json.dumps(event,sort_keys=True,separators=(",",":"),ensure_ascii=False)
