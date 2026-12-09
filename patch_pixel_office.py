"""Add a small localhost event bridge to Pixel Office's existing SSE backend.

Usage: py patch_pixel_office.py ..\\pixel-office   (Pixel Office klasörünün yolu)
No packages required. Creates server/index.ts.bak before first modification.
"""
from pathlib import Path
import argparse

SNIPPET = r'''      case "POST bridge": {
        // Read-only display bridge for local research workflow events.
        // No model execution, file writes, commands, or permission changes.
        const body = asObject(await readJson(req));
        const types = new Set(["run_start", "routing", "route", "agent_start", "delta", "agent_done", "agent_error", "run_done"]);
        const eventType = body.type;
        const runId = body.runId;
        if (typeof eventType !== "string" || !types.has(eventType)) throw new HttpError(400, "Unsupported bridge event type");
        if (typeof runId !== "string" || !/^[a-zA-Z0-9-]{8,64}$/.test(runId)) throw new HttpError(400, "Invalid runId");
        const knownAgent = (value: unknown) => typeof value === "string" && office.agents.some((a) => a.id === value);
        const bounded = (value: unknown, max: number) => typeof value === "string" && value.length <= max;
        if (eventType === "run_start" && (!bounded(body.text, 2000) || body.target !== null)) throw new HttpError(400, "Invalid run_start");
        if (eventType === "routing" && !knownAgent(body.leadId)) throw new HttpError(400, "Invalid routing");
        if (eventType === "route") {
          if (!knownAgent(body.leadId) || !bounded(body.note, 500) || !Array.isArray(body.assignments) || body.assignments.length > 6 ||
              !body.assignments.every((a: unknown) => !!a && typeof a === "object" && knownAgent((a as Record<string, unknown>).agentId) && bounded((a as Record<string, unknown>).task, 500)))
            throw new HttpError(400, "Invalid route");
        }
        if (eventType === "agent_start" && (!knownAgent(body.agentId) || !bounded(body.task, 500) || (body.from !== null && !knownAgent(body.from))))
          throw new HttpError(400, "Invalid agent_start");
        if (eventType === "delta" && (!knownAgent(body.agentId) || !bounded(body.text, 12000))) throw new HttpError(400, "Invalid delta");
        if (eventType === "agent_done" && (!knownAgent(body.agentId) || !bounded(body.text, 12000) || typeof body.tokens !== "number" || !Number.isInteger(body.tokens) || body.tokens < 0))
          throw new HttpError(400, "Invalid agent_done");
        if (eventType === "agent_error" && (!knownAgent(body.agentId) || !bounded(body.error, 2000))) throw new HttpError(400, "Invalid agent_error");
        broadcast(body as unknown as OfficeEvent);
        return sendJson(res, 200, { ok: true });
      }
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pixel_office_directory", type=Path)
    args = ap.parse_args()
    target = args.pixel_office_directory / "server" / "index.ts"
    if not target.is_file():
        raise SystemExit(f"Could not find: {target}")
    source = target.read_text(encoding="utf-8")
    if 'case "POST bridge"' in source:
        print("Bridge already installed; no change made.")
        return
    anchor = '      case "POST message": {'
    if source.count(anchor) != 1:
        raise SystemExit("Expected insertion location not found; repository version differs. No change made.")
    backup = target.with_suffix(".ts.bak")
    if not backup.exists():
        backup.write_text(source, encoding="utf-8")
    target.write_text(source.replace(anchor, SNIPPET + anchor), encoding="utf-8")
    print(f"Bridge installed in {target}")
    print(f"Backup: {backup}")
    print("If npm run dev is already running, the server should restart automatically.")


if __name__ == "__main__":
    main()
