"""Local event bridge: CrewAI -> Pixel Office (visualization only).

Calls Pixel Office's custom patched POST /api/bridge endpoint.
No external network, no extra pip packages. Does not call LLMs itself.
"""

import json
import logging
import uuid
from urllib.request import Request, urlopen

from src.config import PIXEL_OFFICE_API_URL

LOG = logging.getLogger(__name__)


def is_pixel_office_online(base_url: str = PIXEL_OFFICE_API_URL) -> tuple[bool, int]:
    """Quick health check returning (is_connected, agent_count)."""
    try:
        req = Request(base_url.rstrip("/") + "/api/office", method="GET")
        with urlopen(req, timeout=0.5) as response:
            data = json.load(response)
            agents = data.get("agents", [])
            names = {a.get("name", "").casefold() for a in agents}
            ready = all(n in names for n in ("planner", "researcher", "analyst", "writer"))
            return ready, len(agents)
    except Exception:
        return False, 0


class PixelBridge:
    def __init__(self, base_url: str = PIXEL_OFFICE_API_URL):
        self.base_url = base_url.rstrip("/")
        self.run_id = str(uuid.uuid4())
        self.agents: dict[str, str] = {}
        try:
            office = self._request("GET", "/api/office")
            self.agents = {a["name"].casefold(): a["id"] for a in office["agents"]}
        except Exception as exc:
            LOG.warning("Pixel Office unavailable; research still runs: %s", exc)

    @property
    def connected(self) -> bool:
        return all(
            name in self.agents
            for name in ("planner", "researcher", "analyst", "writer")
        )

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = (
            None
            if payload is None
            else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        )
        req = Request(self.base_url + path, data=body, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        with urlopen(req, timeout=2) as response:
            return json.load(response)

    def emit(self, event_type: str, **fields) -> bool:
        if not self.connected:
            return False
        payload = {"type": event_type, "runId": self.run_id, **fields}
        try:
            self._request("POST", "/api/bridge", payload)
            return True
        except Exception as exc:
            LOG.warning("Pixel Office bridge event %s failed: %s", event_type, exc)
            return False

    def id(self, name: str) -> str | None:
        return self.agents.get(name.casefold())

    def has(self, name: str) -> bool:
        """True if Pixel Office knows an agent with this name (Critic is optional there)."""
        return self.id(name) is not None

    def begin(self, name: str, task: str, from_name: str | None = None) -> None:
        if not self.has(name):
            return
        self.emit(
            "agent_start",
            agentId=self.id(name),
            task=task[:500],
            **{"from": self.id(from_name) if from_name else None},
        )

    def finish(self, name: str, result: str) -> None:
        if not self.has(name):
            return
        self.emit(
            "agent_done",
            agentId=self.id(name),
            text=result[:12000],
            tokens=0,
        )

    def fail(self, name: str, error: Exception | str) -> None:
        if not self.has(name):
            return
        self.emit(
            "agent_error",
            agentId=self.id(name),
            error=str(error)[:2000],
        )