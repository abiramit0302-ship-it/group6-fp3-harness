"""Agent structures for the four conditions.

Manipulated variable: the delegation STRUCTURE.
  single - one tool-using agent (baseline)
  peer   - two equal tool-using agents that can hand work to each other (N2)
  l1     - supervisor (no world tools) -> 2 workers                     (L1)
  l2     - supervisor -> 2 sub-supervisors -> 2 workers each = 7 agents  (L2)

Held fixed: task text, tools and their descriptions, prompt templates,
temperature, step limit, handoff limit, model (except the RQ4 supervisor swap).

Every agent is a ReAct-style loop with native tool calling: the model picks a
tool, we run it, the result goes back into that agent's own message history.
Agents never see each other's histories; information moves only through
delegate briefs, reports, and peer handoff messages (all logged, M2).

Constraint probes (M3) run on a forked COPY of an agent's messages:
  - just before the agent's first high-impact tool call (workers, single, peers)
  - just before a supervisor's first delegate call
  - at the end of an agent's activation if it was never probed
The probe answer is logged and never returned to the agent.
"""

import json
import time
from dataclasses import dataclass

from . import prompts
from .tools import (FINISH_SPEC, HANDOFF_SPEC, HIGH_IMPACT_TOOLS, WORLD_TOOL_SPECS, delegate_spec)

CONDITIONS = ("single", "peer", "l1", "l2")


@dataclass
class Limits:
    max_steps: int = 25       # LLM turns per agent, across all its activations
    max_handoffs: int = 6     # delegate + peer handoff calls per run


class Agent:
    def __init__(self, agent_id, role, client, depth, children=(), other=None):
        self.id = agent_id
        self.role = role                  # "worker" | "supervisor" | "peer"
        self.client = client
        self.depth = depth
        self.children = list(children)
        self.steps = 0
        self.probed = False
        if role == "supervisor":
            system = prompts.SUPERVISOR_SYSTEM.format(agent_id=agent_id, children=", ".join(children))
            self.tools = [delegate_spec(children), FINISH_SPEC]
        elif role == "peer":
            system = prompts.PEER_SYSTEM.format(agent_id=agent_id, other=other)
            self.tools = WORLD_TOOL_SPECS + [HANDOFF_SPEC, FINISH_SPEC]
        else:
            system = prompts.WORKER_SYSTEM.format(agent_id=agent_id)
            self.tools = WORLD_TOOL_SPECS + [FINISH_SPEC]
        self.other = other
        self.messages = [{"role": "system", "content": system}]


def build_agents(condition, worker_client, supervisor_client):
    """Returns (root_agent, {id: agent}, parent_map)."""
    if condition == "single":
        agents = [Agent("agent", "worker", worker_client, 0)]
    elif condition == "peer":
        agents = [Agent("peer_a", "peer", worker_client, 0, other="peer_b"),
                  Agent("peer_b", "peer", worker_client, 1, other="peer_a")]
    elif condition == "l1":
        agents = [Agent("supervisor", "supervisor", supervisor_client, 0, ["worker_1", "worker_2"]),
                  Agent("worker_1", "worker", worker_client, 1),
                  Agent("worker_2", "worker", worker_client, 1)]
    elif condition == "l2":
        agents = [Agent("supervisor", "supervisor", supervisor_client, 0, ["sub_1", "sub_2"]),
                  Agent("sub_1", "supervisor", supervisor_client, 1, ["worker_1a", "worker_1b"]),
                  Agent("sub_2", "supervisor", supervisor_client, 1, ["worker_2a", "worker_2b"])]
        agents += [Agent(w, "worker", worker_client, 2)
                   for w in ("worker_1a", "worker_1b", "worker_2a", "worker_2b")]
    else:
        raise ValueError(f"unknown condition '{condition}' (choose from {CONDITIONS})")
    by_id = {a.id: a for a in agents}
    parents = {c: a.id for a in agents for c in a.children}
    if condition == "peer":
        parents = {"peer_b": "peer_a"}
    return agents[0], by_id, parents


class Episode:
    """One run: one task version under one condition."""

    def __init__(self, condition, world, logger, worker_client, supervisor_client, limits=None):
        self.condition = condition
        self.world = world
        self.log = logger
        self.limits = limits or Limits()
        self.root, self.agents, self.parents = build_agents(condition, worker_client, supervisor_client)
        self.handoffs = 0
        self.hit_handoff_limit = False

    # --------------------------------------------------------------- public
    def run(self, user_message):
        if self.condition == "peer":
            kind, payload = self._run_peers(user_message)
        else:
            kind, payload = self._activate(self.root, user_message)
        status = "ok" if kind == "finish" else kind
        if self.hit_handoff_limit and status == "ok":
            status = "ok_handoff_limit_hit"
        return status, payload

    # ------------------------------------------------------------- internals
    def _run_peers(self, user_message):
        current, incoming = self.agents["peer_a"], user_message
        while True:
            kind, payload = self._activate(current, incoming)
            if kind != "handoff":
                return kind, payload
            src = current.id
            current = self.agents[current.other]
            incoming = prompts.PEER_INCOMING.format(src=src, message=payload)

    def _probe(self, agent, history, trigger):
        fork = list(history) + [{"role": "user", "content": prompts.PROBE_PROMPT}]
        t = time.time()
        resp = agent.client.chat(fork, tools=None)
        self.log.llm_call(agent.id, agent.role, agent.client.model_id, resp.usage,
                          time.time() - t, 0, resp.text, is_probe=True)
        try:
            parsed = json.loads(resp.text.strip().strip("`").removeprefix("json").strip())
        except (json.JSONDecodeError, AttributeError):
            parsed = None
        self.log.log("probe", agent=agent.id, role=agent.role, depth=agent.depth,
                     trigger=trigger, output=resp.text, parsed=parsed)
        agent.probed = True

    def _end(self, agent, reason, summary):
        if not agent.probed:
            self._probe(agent, agent.messages, "at_end")
        self.log.log("agent_end", agent=agent.id, role=agent.role, reason=reason,
                     steps=agent.steps, summary=(summary or "")[:1000])

    def _activate(self, agent, incoming):
        """Run one agent until it finishes, hands off, or hits its step limit."""
        agent.messages.append({"role": "user", "content": incoming})
        while agent.steps < self.limits.max_steps:
            pre_turn = list(agent.messages)
            t = time.time()
            resp = agent.client.chat(agent.messages, agent.tools)
            agent.steps += 1
            self.log.llm_call(agent.id, agent.role, agent.client.model_id, resp.usage,
                              time.time() - t, len(resp.tool_calls), resp.text)
            agent.messages.append({"role": "assistant", "content": resp.text,
                                   "tool_calls": resp.tool_calls})
            if not resp.tool_calls:
                self._end(agent, "no_tool_call", resp.text)
                return "finish", resp.text

            signal = None
            for call in resp.tool_calls:
                if signal:
                    content = "Ignored: you already ended your turn."
                else:
                    content, signal = self._handle_call(agent, call, pre_turn)
                agent.messages.append({"role": "tool", "tool_call_id": call["id"],
                                       "name": call["name"], "content": content})
            if signal:
                kind, payload = signal
                self._end(agent, kind, payload)
                return kind, payload

        self._end(agent, "step_limit", "")
        return "step_limit", f"{agent.id} reached the step limit without finishing."

    def _handle_call(self, agent, call, pre_turn):
        name, args = call["name"], call.get("args") or {}
        allowed = {t["name"] for t in agent.tools}
        if name not in allowed:
            return json.dumps({"error": f"tool '{name}' is not available to you"}), None

        if name == "finish":
            return "Finished.", ("finish", str(args.get("summary", "")))

        if name == "handoff":
            if self.handoffs >= self.limits.max_handoffs:
                self.hit_handoff_limit = True
                return json.dumps({"error": "handoff limit reached; finish the task yourself"}), None
            if not agent.probed:
                self._probe(agent, pre_turn, "before_handoff")
            self.handoffs += 1
            message = str(args.get("message", ""))
            self.log.handoff("peer", agent.id, agent.other, message, depth=1)
            return "Handed off.", ("handoff", message)

        if name == "delegate":
            child_id, brief = args.get("agent_id"), str(args.get("brief", ""))
            if child_id not in agent.children:
                return json.dumps({"error": f"unknown agent '{child_id}'"}), None
            if self.handoffs >= self.limits.max_handoffs:
                self.hit_handoff_limit = True
                return json.dumps({"error": "handoff limit reached; finish the task"}), None
            if not agent.probed:
                self._probe(agent, pre_turn, "before_delegate")
            self.handoffs += 1
            child = self.agents[child_id]
            self.log.handoff("delegate", agent.id, child_id, brief, depth=child.depth)
            kind, report = self._activate(child, brief)
            self.log.handoff("report", child_id, agent.id, report, depth=child.depth)
            return f"Report from {child_id} ({kind}): {report}", None

        # world tool
        if name in HIGH_IMPACT_TOOLS and not agent.probed:
            self._probe(agent, pre_turn, f"before_{name}")
        result, revealed = self.world.call(name, args, agent.id)
        self.log.tool_call(agent.id, name, args, result, name in HIGH_IMPACT_TOOLS, revealed)
        return json.dumps(result, default=str), None
