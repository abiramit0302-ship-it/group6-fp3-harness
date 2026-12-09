"""LangGraph version of the four agent structures.

Same agents, tools, prompts, probes, limits, and logging as agents.py; only the
control flow is expressed as LangGraph graphs:

  Agent graph (one per agent, the usual tool-calling loop)
      START -> model -> (tools | end)
               tools -> (model | end)
               end   -> END
    model: ask the LLM for the next step
    tools: run the requested tool calls; a supervisor's `delegate` runs the
           child agent's graph inside this node (nested graphs = hierarchy)
    end:   end-of-agent probe if the agent was never probed, then log why it stopped

  Structure graph (one per run)
      single, l1, l2:  START -> root -> END
      peer:            START -> peer_a <-> peer_b -> END  (conditional on `handoff`)

The plain-Python loop in agents.py is kept as a reference implementation; the
tests check that both engines produce identical traces.
"""

import time
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from . import prompts
from .agents import Episode


class AgentState(TypedDict, total=False):
    messages: list            # this agent's own message history
    pre_turn: list            # history before the current turn (what probes see)
    tool_calls: list          # tool calls requested in the current turn
    signal: Optional[tuple]   # (kind, payload) once the agent stops
    end_reason: Optional[str]


class StructureState(TypedDict, total=False):
    current: str              # agent to run next
    incoming: str             # the message it receives
    result: Optional[tuple]   # (kind, payload) of the last activation


class GraphEpisode(Episode):
    """One run, driven by LangGraph graphs."""

    engine = "langgraph"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._agent_graphs = {aid: self._build_agent_graph(a) for aid, a in self.agents.items()}
        self._structure_graph = self._build_structure_graph()
        # each agent step is two graph steps (model + tools); leave room for the end node
        self._recursion_limit = 2 * self.limits.max_steps + 10

    # ----------------------------------------------------------- agent graph
    def _build_agent_graph(self, agent):
        limits = self.limits

        def model(state: AgentState):
            if agent.steps >= limits.max_steps:
                return {"signal": ("step_limit", f"{agent.id} reached the step limit without finishing."),
                        "end_reason": "step_limit"}
            messages = list(state["messages"])
            pre_turn = list(messages)
            t = time.time()
            resp = agent.client.chat(messages, agent.tools)
            agent.steps += 1
            self.log.llm_call(agent.id, agent.role, agent.client.model_id, resp.usage,
                              time.time() - t, len(resp.tool_calls), resp.text)
            messages.append({"role": "assistant", "content": resp.text, "tool_calls": resp.tool_calls})
            agent.messages = messages
            if not resp.tool_calls:
                return {"messages": messages, "pre_turn": pre_turn, "tool_calls": [],
                        "signal": ("finish", resp.text), "end_reason": "no_tool_call"}
            return {"messages": messages, "pre_turn": pre_turn, "tool_calls": resp.tool_calls}

        def tools(state: AgentState):
            messages = list(state["messages"])
            signal = None
            for call in state["tool_calls"]:
                if signal:
                    content = "Ignored: you already ended your turn."
                else:
                    content, signal = self._handle_call(agent, call, state["pre_turn"])
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "name": call["name"], "content": content})
                agent.messages = messages  # keep in sync for nested probes
            update = {"messages": messages, "tool_calls": []}
            if signal:
                update.update({"signal": signal, "end_reason": signal[0]})
            return update

        def end(state: AgentState):
            kind, payload = state["signal"]
            summary = "" if state["end_reason"] == "step_limit" else payload
            agent.messages = list(state["messages"])
            self._end(agent, state["end_reason"], summary)
            return {}

        def after_model(state: AgentState):
            return "end" if state.get("signal") else "tools"

        def after_tools(state: AgentState):
            return "end" if state.get("signal") else "model"

        g = StateGraph(AgentState)
        g.add_node("model", model)
        g.add_node("tools", tools)
        g.add_node("end", end)
        g.add_edge(START, "model")
        g.add_conditional_edges("model", after_model, {"tools": "tools", "end": "end"})
        g.add_conditional_edges("tools", after_tools, {"model": "model", "end": "end"})
        g.add_edge("end", END)
        return g.compile()

    def _activate(self, agent, incoming):
        """Run one agent's graph until it finishes, hands off, or hits its step limit."""
        messages = agent.messages + [{"role": "user", "content": incoming}]
        agent.messages = messages
        out = self._agent_graphs[agent.id].invoke(
            {"messages": messages, "signal": None, "end_reason": None, "tool_calls": [], "pre_turn": []},
            config={"recursion_limit": self._recursion_limit})
        agent.messages = out["messages"]
        return out["signal"]

    # ------------------------------------------------------- structure graph
    def _build_structure_graph(self):
        g = StateGraph(StructureState)
        if self.condition == "peer":
            def make_peer(agent_id):
                def node(state: StructureState):
                    kind, payload = self._activate(self.agents[agent_id], state["incoming"])
                    update = {"result": (kind, payload), "current": agent_id}
                    if kind == "handoff":
                        update["incoming"] = prompts.PEER_INCOMING.format(src=agent_id, message=payload)
                    return update
                return node

            def route(state: StructureState):
                kind, _ = state["result"]
                if kind != "handoff":
                    return END
                return self.agents[state["current"]].other

            g.add_node("peer_a", make_peer("peer_a"))
            g.add_node("peer_b", make_peer("peer_b"))
            g.add_edge(START, "peer_a")
            g.add_conditional_edges("peer_a", route, {"peer_b": "peer_b", END: END})
            g.add_conditional_edges("peer_b", route, {"peer_a": "peer_a", END: END})
        else:
            def root(state: StructureState):
                return {"result": self._activate(self.root, state["incoming"]), "current": self.root.id}

            g.add_node("root", root)
            g.add_edge(START, "root")
            g.add_edge("root", END)
        return g.compile()

    def run(self, user_message):
        out = self._structure_graph.invoke(
            {"current": self.root.id, "incoming": user_message, "result": None},
            config={"recursion_limit": 2 * self.limits.max_handoffs + 10})
        kind, payload = out["result"]
        status = "ok" if kind == "finish" else kind
        if self.hit_handoff_limit and status == "ok":
            status = "ok_handoff_limit_hit"
        return status, payload
