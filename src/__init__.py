"""Multi-Agent Research Assistant package.

CrewAI's optional tracing and telemetry are turned off before CrewAI is imported.
On 16.12 an evaluation run hung after an agent had finished: CrewAI was waiting
for its background trace/telemetry thread, and a "View trace? [y/N]" prompt in
the terminal blocked runs. This project sends nothing to CrewAI's servers.
Values already set in the environment are kept.
"""

import os

for _key, _value in (
    ("CREWAI_TRACING_ENABLED", "false"),
    ("CREWAI_DISABLE_TELEMETRY", "true"),
    ("OTEL_SDK_DISABLED", "true"),
):
    os.environ.setdefault(_key, _value)
