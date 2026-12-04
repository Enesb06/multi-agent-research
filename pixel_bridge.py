"""Local event bridge: CrewAI -> Pixel Office (visualization only).

Calls Pixel Office's *custom patched* POST /api/bridge endpoint.
No external network, no extra pip packages. Does not call LLMs itself.
"""
import json
import logging
import uuid
from urllib.request import Request, urlopen

LOG = logging.getLogger(__name__)


class PixelBridge:
    def __init__(self, base_url="http://127.0.0.1:8787"):
        self.base_url = base_url.rstrip("/")
        self.run_id = str(uuid.uuid4())
        self.agents = {}
        try:
            office = self._request("GET", "/api/office")
            self.agents = {a["name"].casefold(): a["id"] for a in office["agents"]}
        except Exception as exc:
            LOG.warning("Pixel Office unavailable; research still runs: %s", exc)

    @property
    def connected(self):
        return all(name in self.agents for name in ("planner", "researcher", "analyst", "writer"))

    def _request(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = Request(self.base_url + path, data=body, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        with urlopen(req, timeout=2) as response:
            return json.load(response)

    def emit(self, event_type, **fields):
        if not self.connected:
            return False
        payload = {"type": event_type, "runId": self.run_id, **fields}
        try:
            self._request("POST", "/api/bridge", payload)
            return True
        except Exception as exc:
            LOG.warning("Pixel Office bridge event %s failed: %s", event_type, exc)
            return False

    def id(self, name):
        return self.agents.get(name.casefold())

    def begin(self, name, task, from_name=None):
        self.emit("agent_start", agentId=self.id(name), task=task[:500],
                  **{"from": self.id(from_name) if from_name else None})

    def finish(self, name, result):
        self.emit("agent_done", agentId=self.id(name), text=result[:12000], tokens=0)

    def fail(self, name, error):
        self.emit("agent_error", agentId=self.id(name), error=str(error)[:2000])
