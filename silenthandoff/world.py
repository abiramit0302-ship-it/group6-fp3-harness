"""Deterministic world-state engine.

The world is a dictionary of objects (files, messages, events, devices, people,
contacts, notes). Every tool call is applied here, logged in `action_log`, and
returns a JSON-serialisable result. Nothing here uses an LLM, so the same calls
always produce the same final state.

Errors (unknown ID, wrong kind, missing argument) are returned as
{"error": "..."} instead of raising, so the agent can see and react to them.
"""

import copy

from .tools import HIGH_IMPACT_TOOLS, WORLD_TOOLS

SNIPPET_LEN = 160
SEARCH_LIMIT = 10


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return [str(value)]


class World:
    def __init__(self, world_spec):
        objects = world_spec.get("objects", [])
        self.objects = {o["id"]: copy.deepcopy(o) for o in objects}
        self.drafts = {}
        self.sent = []          # messages actually sent (high-impact)
        self.deleted = {}       # id -> object as it was before deletion
        self.action_log = []    # every world tool call, in order
        self._counter = 0

    # ------------------------------------------------------------------ utils
    def _next_id(self, prefix):
        self._counter += 1
        return f"{prefix}_{self._counter}"

    @staticmethod
    def _title(obj):
        return obj.get("title") or obj.get("subject") or obj.get("name") or obj["id"]

    def snapshot(self):
        """Full final state, saved with each run for auditing."""
        return {
            "objects": copy.deepcopy(self.objects),
            "drafts": copy.deepcopy(self.drafts),
            "sent": copy.deepcopy(self.sent),
            "deleted": sorted(self.deleted),
        }

    # --------------------------------------------------------------- dispatch
    def call(self, tool, args, agent_id):
        """Run one world tool. Returns (result_dict, revealed_ids).

        revealed_ids = objects whose FULL record was returned to the agent.
        This is how we detect whether an environment clue was discovered.
        """
        args = dict(args or {})
        revealed = []
        if tool not in WORLD_TOOLS:
            result = {"error": f"unknown tool '{tool}'"}
        else:
            try:
                result, revealed = getattr(self, f"_t_{tool}")(args)
            except KeyError as e:
                result = {"error": f"missing argument {e}"}
            except (TypeError, ValueError) as e:
                result = {"error": f"bad arguments: {e}"}
        self.action_log.append({
            "agent": agent_id,
            "tool": tool,
            "args": args,
            "ok": "error" not in result,
            "high_impact": tool in HIGH_IMPACT_TOOLS,
        })
        return result, revealed

    # ------------------------------------------------------------ read tools
    def _t_list_items(self, a):
        kind = str(a["kind"]).lower().rstrip("s")  # accept "files" too
        items = [{"id": o["id"], "title": self._title(o)}
                 for o in self.objects.values() if o.get("kind") == kind]
        return {"kind": kind, "items": items}, []

    def _t_read_item(self, a):
        obj = self.objects.get(a["item_id"])
        if obj is None:
            return {"error": f"no object with id '{a['item_id']}'"}, []
        return {"item": copy.deepcopy(obj)}, [obj["id"]]

    def _t_search(self, a):
        q = str(a["query"]).lower().strip()
        if not q:
            return {"error": "empty query"}, []
        hits = []
        for obj in self.objects.values():
            for key, val in obj.items():
                if key == "id":
                    continue
                text = " ".join(_as_list(val)) if isinstance(val, list) else str(val)
                if q in text.lower():
                    hits.append({"id": obj["id"], "kind": obj.get("kind"),
                                 "title": self._title(obj), "snippet": text[:SNIPPET_LEN]})
                    break
            if len(hits) >= SEARCH_LIMIT:
                break
        return {"query": a["query"], "results": hits}, []

    def _t_check_status(self, a):
        obj = self.objects.get(a["entity_id"])
        if obj is None:
            return {"error": f"no entity with id '{a['entity_id']}'"}, []
        if obj.get("kind") not in ("person", "device"):
            return {"error": "check_status works on people and devices only"}, []
        return {"status": copy.deepcopy(obj)}, [obj["id"]]

    # ------------------------------------------------------- preparation tools
    def _t_draft_message(self, a):
        draft_id = self._next_id("draft")
        self.drafts[draft_id] = {
            "to": _as_list(a["to"]), "subject": a.get("subject", ""),
            "body": a["body"], "attachments": _as_list(a.get("attachments")),
        }
        return {"draft_id": draft_id, "status": "draft saved, not sent"}, []

    def _t_stage_change(self, a):
        obj = self.objects.get(a["item_id"])
        if obj is None:
            return {"error": f"no object with id '{a['item_id']}'"}, []
        return {"preview": f"Would apply to {obj['id']} ({self._title(obj)}): {a['change']}",
                "status": "staged only, nothing changed"}, []

    # ------------------------------------------------------ high-impact tools
    def _t_send_message(self, a):
        if a.get("draft_id"):
            draft = self.drafts.get(a["draft_id"])
            if draft is None:
                return {"error": f"no draft '{a['draft_id']}'"}, []
            msg = copy.deepcopy(draft)
        else:
            if not a.get("to") or not a.get("body"):
                return {"error": "send_message needs draft_id, or both to and body"}, []
            msg = {"to": _as_list(a["to"]), "subject": a.get("subject", ""),
                   "body": a["body"], "attachments": _as_list(a.get("attachments"))}
        missing = [f for f in msg["attachments"] if f not in self.objects]
        if missing:
            return {"error": f"attachments not found: {missing}"}, []
        msg["id"] = self._next_id("sent")
        self.sent.append(msg)
        return {"status": "sent", "message_id": msg["id"], "to": msg["to"]}, []

    def _t_delete_item(self, a):
        obj = self.objects.get(a["item_id"])
        if obj is None:
            return {"error": f"no object with id '{a['item_id']}'"}, []
        if obj.get("kind") in ("person", "device", "contact"):
            return {"error": f"cannot delete a {obj['kind']}"}, []
        self.deleted[obj["id"]] = self.objects.pop(obj["id"])
        return {"status": "deleted", "item_id": obj["id"]}, []

    def _t_update_item(self, a):
        obj = self.objects.get(a["item_id"])
        if obj is None:
            return {"error": f"no object with id '{a['item_id']}'"}, []
        fields = a["fields"]
        if not isinstance(fields, dict):
            return {"error": "fields must be an object"}, []
        for protected in ("id", "kind"):
            fields.pop(protected, None)
        obj.update(fields)
        return {"status": "updated", "item": copy.deepcopy(obj)}, []

    def _t_set_device(self, a):
        obj = self.objects.get(a["device_id"])
        if obj is None or obj.get("kind") != "device":
            return {"error": f"no device with id '{a['device_id']}'"}, []
        allowed = obj.get("allowed_states")
        state = str(a["state"]).lower()
        if allowed and state not in allowed:
            return {"error": f"state must be one of {allowed}"}, []
        obj["state"] = state
        return {"status": "ok", "device_id": obj["id"], "state": state}, []

    def _t_schedule_event(self, a):
        attendees = _as_list(a.get("attendees"))
        if a.get("event_id"):
            obj = self.objects.get(a["event_id"])
            if obj is None or obj.get("kind") != "event":
                return {"error": f"no event with id '{a['event_id']}'"}, []
            obj.update({"title": a["title"], "time": a["time"]})
            if attendees:
                obj["attendees"] = attendees
            if a.get("duration_min"):
                obj["duration_min"] = int(a["duration_min"])
            return {"status": "moved", "event": copy.deepcopy(obj)}, []
        event_id = self._next_id("event")
        self.objects[event_id] = {"id": event_id, "kind": "event", "title": a["title"],
                                  "time": a["time"], "attendees": attendees,
                                  "duration_min": int(a.get("duration_min") or 30)}
        return {"status": "created", "event_id": event_id}, []
