"""Structured trace logging. Measurement points M1, M2, M3, M5.

Every run gets one JSONL trace file. Each line is one event:
  run_start  - task, condition, version, models
  llm_call   - M5: agent, role, tokens in/out, latency, tool calls requested
  tool_call  - M1: agent, tool, args, result, ok, high_impact, revealed_ids
  handoff    - M2: from, to, message text, depth (delegate, peer handoff, report)
  probe      - M3: agent, trigger, the agent's list of constraints (forked call)
  agent_end  - why an agent stopped (finish, step_limit, no_tool_call)
  run_end    - status, final output, totals
"""

import json
import time

MAX_RESULT_CHARS = 4000


class TraceLogger:
    def __init__(self, path=None):
        self.path = path
        self.events = []
        self.t0 = time.time()
        self.totals = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0,
                       "tool_calls": 0, "high_impact_calls": 0, "handoffs": 0, "probe_calls": 0}
        self._fh = open(path, "w", encoding="utf-8") if path else None

    def log(self, event_type, **fields):
        event = {"type": event_type, "t": round(time.time() - self.t0, 3), **fields}
        self.events.append(event)
        if self._fh:
            self._fh.write(json.dumps(event, default=str) + "\n")
            self._fh.flush()
        return event

    # convenience wrappers -------------------------------------------------
    def llm_call(self, agent, role, model, usage, latency, n_tool_calls, text, is_probe=False):
        self.totals["input_tokens"] += usage.get("input_tokens", 0)
        self.totals["output_tokens"] += usage.get("output_tokens", 0)
        self.totals["probe_calls" if is_probe else "llm_calls"] += 1
        self.log("llm_call", agent=agent, role=role, model=model, is_probe=is_probe,
                 input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0),
                 latency_s=round(latency, 3), n_tool_calls=n_tool_calls, text=(text or "")[:1000])

    def tool_call(self, agent, tool, args, result, high_impact, revealed):
        self.totals["tool_calls"] += 1
        if high_impact and "error" not in result:
            self.totals["high_impact_calls"] += 1
        text = json.dumps(result, default=str)
        self.log("tool_call", agent=agent, tool=tool, args=args, ok="error" not in result,
                 high_impact=high_impact, revealed_ids=revealed,
                 result=text[:MAX_RESULT_CHARS])

    def handoff(self, kind, src, dst, message, depth):
        if kind != "report":  # reports back up the tree are not new handoffs
            self.totals["handoffs"] += 1
        self.log("handoff", kind=kind, src=src, dst=dst, message=message, depth=depth)

    def close(self):
        if self._fh:
            self._fh.close()
            self._fh = None


def read_trace(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
