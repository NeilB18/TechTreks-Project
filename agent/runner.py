"""Qwen function-calling loop for one incoming chat message.

TripAgent keeps one conversation per trip (OpenAI chat format) and calls Qwen
through Model Studio's OpenAI-compatible endpoint.
"""

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from difflib import SequenceMatcher
from dataclasses import dataclass, field
from pathlib import Path

from openai import OpenAI

from agent import config, photos
from agent.backend.protocol import Backend, ToolError, dispatch, is_mutation
from agent.enrich import enrich
from agent.tools.schemas import ALL_TOOLS, BACKEND_TOOL_SCHEMAS

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system_prompt.md").read_text()
PAYER_CONFIRMS = {"edit_expense", "delete_expense", "record_refund"}
# Tools that take a trip_id. A chat only ever acts on its own trip, whatever id the model passes.
TRIP_TOOLS = {t["function"]["name"] for t in BACKEND_TOOL_SCHEMAS
              if "trip_id" in t["function"]["parameters"]["properties"]}
# update_trip fields that count as trip changes (specs.md); name, leader and settings are the group's own.
TRIP_CHANGE_FIELDS = {"destination", "start_date", "end_date", "base_currency", "status", "group_budget"}
# After these, the runner checks the budget of everyone affected (specs.md: after every expense,
# check everyone in the split). Done in code because the model sometimes skipped people.
BUDGET_CHECK_AFTER = {"log_expense", "edit_expense", "record_refund", "remove_member"}
# Planning only happens when someone asks: these don't run on a message that didn't @mention the bot (which it only
# sees with BOT_FORWARD_ALL on, for automatic expense logging).
PLAN_TOOLS = {"save_idea", "add_activity", "remove_activity"}
CONFIRM_WORDS = re.compile(r"\b(confirm|yes)\b", re.I)
# Live evals: after a change the model often wrote its confirmation as plain text, which cost a nudge and a whole
# extra model call (~2 s) before it sent it properly. Saying so in the tool result fixes most of that.
REPLY_HINT = "Saved. Confirm it in the group now with send_message (last: true if nothing else is left); plain text isn't delivered."
UNDELIVERED_NOTE = (
    "[runner] Your last text was not delivered: nobody sees text outside send_message. "
    "If it was meant for the group, send it now with send_message. If it wasn't meant to be sent, reply with nothing."
)


@dataclass
class ChatEvent:
    sender_id: str
    text: str  # every message comes from the group chat: GroupMe bots can't send or receive DMs
    mentioned: bool = True
    time: str | None = None
    chat_user_id: str | None = None  # the sender's GroupMe user id, when the chat adapter knows it
    image_urls: list[str] = field(default_factory=list)  # photos posted with the message (receipts)


@dataclass
class ToolCall:
    name: str
    input: dict
    result: dict | None = None
    error: str | None = None
    by_runner: bool = False  # made by the runner itself (automatic budget checks), not the model


@dataclass
class TurnResult:
    tool_calls: list[ToolCall] = field(default_factory=list)
    outbox: list[dict] = field(default_factory=list)  # {"to": "group", "text": ...}
    stray_text: list[str] = field(default_factory=list)  # text outside send_message (not delivered)
    stop_reason: str | None = None
    usage: list[dict] = field(default_factory=list)  # one per model call, plus "seconds" and "thinking"
    photo_seconds: float = 0.0  # time spent reading attached photos, before the first model call


def make_client() -> OpenAI:
    key = os.environ.get(config.API_KEY_ENV)
    if not key:
        raise RuntimeError(f"Set {config.API_KEY_ENV} to your Model Studio API key")
    # A stuck request otherwise waits 10 minutes; fail fast and let the client retry.
    return OpenAI(api_key=key, base_url=config.base_url(), timeout=config.REQUEST_TIMEOUT_S, max_retries=4)


class TripAgent:
    def __init__(self, backend: Backend, trip_id: str, client: OpenAI | None = None,
                 model: str = config.MODEL, enable_thinking: bool = config.ENABLE_THINKING,
                 history: list[dict] | None = None):
        self.backend = backend
        self.trip_id = trip_id
        self.client = client or make_client()
        self.model = model
        self.enable_thinking = enable_thinking
        # Plain JSON-serializable dicts, so the bot can store and reload them between webhooks.
        self.history: list[dict] = list(history or [])
        self.sender_id: str | None = None
        self.event: ChatEvent | None = None
        # Set once a tool call changes trip data this turn. If the turn then fails, the bot must not rerun it,
        # or the change (an expense, a payback) would be saved twice.
        self.mutated = False
        self.photo_seconds = 0.0

    def _event_text(self, ev: ChatEvent) -> str:
        state = self.backend.summary(self.trip_id)
        names = {m["id"]: m["name"] for m in state["members"]}
        lines = [f"sender: {names.get(ev.sender_id, ev.sender_id)} ({ev.sender_id})",
                 f"mentioned: {str(ev.mentioned).lower()}"]
        if ev.time:
            lines.append(f"time: {ev.time}")
            today = _day_of(ev.time)
            if today:
                # Live evals: "by Friday" became Mar 13, a Saturday. Spell the week out instead of trusting the
                # model's weekday arithmetic.
                lines.append("calendar: " + ", ".join(
                    f"{(today + timedelta(n)):%a} {(today + timedelta(n)).isoformat()}" + (" (today)" if n == 0 else "")
                    for n in range(8)))
        lines.append(f"message: {ev.text}")
        # Read once here and kept as text, so the history never holds an image.
        started = time.monotonic()
        urls = ev.image_urls[:3]
        if len(urls) > 1:  # read side by side: two receipts took ~6 s one after the other
            with ThreadPoolExecutor(max_workers=len(urls)) as pool:
                read = list(pool.map(lambda u: photos.read_photo(self.client, u, self.model), urls))
        else:
            read = [photos.read_photo(self.client, u, self.model) for u in urls]
        lines += [f"photo: {line}" for line in read]
        self.photo_seconds = time.monotonic() - started
        return (f"<trip_state>\n{json.dumps(state, sort_keys=True)}\n</trip_state>\n"
                f"<event>\n" + "\n".join(lines) + "\n</event>")

    def _call(self, thinking: bool | None = None):
        thinking = self.enable_thinking if thinking is None else thinking
        return self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *self.history],
            tools=ALL_TOOLS,
            tool_choice="auto",
            parallel_tool_calls=True,
            extra_body={"enable_thinking": thinking,
                        **({"thinking_budget": config.THINKING_BUDGET}
                           if thinking and config.THINKING_BUDGET else {})},
        )

    def _trip_guard(self, name: str, args: dict) -> str | None:
        """Keep every tool call on this chat's trip. The model's trip_id is filled in or checked, and expense and
        poll ids must belong to this trip: the backend looks those ids up across every trip."""
        if name in TRIP_TOOLS:
            if args.get("trip_id") not in (None, self.trip_id):
                return f"Not done: this chat can only see and change its own trip ({self.trip_id})."
            args["trip_id"] = self.trip_id
        trip = None
        for key, kind, id_field in (("expense_id", "expenses", "expense_id"), ("poll_id", "polls", "id")):
            if args.get(key) is None:
                continue
            trip = trip or self.backend.get_trip(trip_id=self.trip_id)
            if args[key] not in {x[id_field] for x in trip[kind]}:
                return f"No {key.removesuffix('_id')} {args[key]!r} on this trip. Check get_trip for the right id."
        return None

    def _payer_guard(self, name: str, args: dict) -> str | None:
        """Edits, deletes and refunds need the payer's OK (specs.md). Enforce it here instead of trusting
        the model: they only go through on a message from the payer, e.g. their "yes" to the question."""
        if name not in PAYER_CONFIRMS:
            return None
        expense = next((e for e in self.backend.get_trip(trip_id=self.trip_id)["expenses"]
                        if e["expense_id"] == args.get("expense_id")), None)
        if expense is None or expense["paid_by"] == self.sender_id:
            return None  # unknown ids are left to the backend's own error
        return (f"Only {expense['paid_by']} (who paid for {expense['description']}) can confirm this. "
                f"Nothing was changed. Ask them in the group, and do it once they reply yes.")

    def _leader_guard(self, name: str, args: dict) -> str | None:
        """Decisions the group routed to the leader only go through on a message from the leader. Live evals saw a
        dropout and a date change done on the requester's own say-so."""
        trip = self.backend.summary(self.trip_id)["trip"]
        leader, routed = trip.get("leader_id"), set(trip.get("leader_approval") or [])
        if not leader or self.sender_id == leader:
            return None
        changes = set(args.get("changes") or {})
        # The group budget is always the leader's call (the prompt says so), routed or not.
        needs = {"remove_member": "member_changes" in routed,
                 "update_trip": "group_budget" in changes or ("trip_changes" in routed and bool(TRIP_CHANGE_FIELDS & changes))}
        if not needs.get(name):
            return None
        if name == "update_trip" and "group_budget" in changes and "trip_changes" not in routed:
            return (f"Not done: only the leader ({leader}) sets the group budget. Ask {leader} in the group, and do "
                    "it once they say so.")
        return (f"Not done: the group routed this to the leader ({leader}), so it only goes through on their message. "
                f"Ask {leader} in the group, and do it once they approve.")

    def _opt_out_guard(self, name: str, args: dict) -> str | None:
        """Someone who opted out of a category but is named in exact amounts or percentages is asked first (the prompt
        says so; split_with drops them by itself). A live eval logged Jake's $20 of a bar tab and asked afterwards."""
        if name not in ("log_expense", "edit_expense"):
            return None
        fields = args if name == "log_expense" else (args.get("changes") or {})
        named = set(fields.get("exact_amounts") or {}) | set(fields.get("percentages") or {})
        category = fields.get("category")
        if not named:
            return None
        summary = self.backend.summary(self.trip_id)
        if category is None and name == "edit_expense":
            category = next((e.get("category") for e in self.backend.get_trip(trip_id=self.trip_id)["expenses"]
                             if e["expense_id"] == args.get("expense_id")), None)
        opted = {pid for pid, cat in summary.get("category_opt_outs") or [] if cat == category}
        waiting = sorted((named & opted) - set(fields.get("override_opt_outs") or []))
        if not waiting or self._asked_last_turn():
            return None
        names = {m["id"]: m["name"] for m in summary["members"]}
        who = ", ".join(names.get(p, p) for p in waiting)
        return (f"Not logged yet: {who} opted out of {category}. Ask them in the group (@mention) whether to include "
                f"them, and log it once they say yes, with override_opt_outs: {waiting}.")

    def _refund_guard(self, name: str) -> str | None:
        """Refunds are a big change (specs.md): the payer confirms the amount first, even when they're the
        one reporting it. So a refund only goes through if the bot's previous turn asked them to confirm."""
        if name != "record_refund" or self._asked_last_turn():
            return None
        return ("Not recorded yet: refunds need a confirmation first. Ask the payer to confirm the refund and "
                "what it means per person (\"Confirm?\"), then record it once they reply yes.")

    def _remove_guard(self, name: str, args: dict) -> str | None:
        """Removing a plan is a small thing, unless it's paid for (linked to an expense) or marked important: then
        the group confirms first, so the bot's previous turn must have asked."""
        if name != "remove_activity":
            return None
        a = next((a for a in self.backend.summary(self.trip_id)["activities"]
                  if a["activity_id"] == args.get("activity_id")), None)
        if a is None or not (a["expense_id"] or a["important"]) or self._asked_last_turn():
            return None
        why = "it's linked to a paid expense" if a["expense_id"] else "it's marked important"
        return (f"Not removed yet: {why}. Ask the group to confirm first (\"Remove {a['name']}? Confirm?\"), "
                "then remove it once they say yes.")

    def _same_time_guard(self, name: str, args: dict) -> None:
        """Two plans at the same time need the person's yes ("are you sure?"). confirm_same_time only counts if the
        bot's previous turn asked; otherwise it's dropped, so the engine reports the clash and the bot asks."""
        if name == "add_activity" and args.get("confirm_same_time") and not self._asked_last_turn():
            args["confirm_same_time"] = False

    def _events(self) -> list[int]:
        """Where each incoming chat message starts in the history (the runner's own notes don't count)."""
        return [i for i, m in enumerate(self.history) if m["role"] == "user" and "<event>" in (m["content"] or "")]

    def _trim_history(self) -> None:
        """Keep the last HISTORY_TURNS messages (each with its tool calls), and drop the <trip_state> from all
        but the newest: the current state is all the model needs, and old copies only cost tokens."""
        events = self._events()
        if len(events) > config.HISTORY_TURNS:
            self.history = self.history[events[-config.HISTORY_TURNS]:]
            events = self._events()
        for i in events[:-1]:
            content = self.history[i]["content"]
            if content.startswith("<trip_state>"):
                self.history[i] = {**self.history[i], "content": content[content.index("<event>"):]}

    def _asked_last_turn(self) -> bool:
        events = self._events()
        if len(events) < 2:
            return False
        last_turn = self.history[events[-2]:events[-1]]
        sent = {m["tool_call_id"] for m in last_turn if m["role"] == "tool" and m["content"] == '{"sent": true}'}
        for m in last_turn:
            for tc in m.get("tool_calls") or []:
                if tc["function"]["name"] != "send_message" or tc["id"] not in sent:
                    continue
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                except ValueError:
                    continue
                text = args.get("text") or ""
                # "Confirm?", or no question mark: "Confirm and I'll log it", "reply yes".
                if "?" in text or CONFIRM_WORDS.search(text):
                    return True
        return False

    def _run_tool(self, name: str, raw_args: str, result: TurnResult) -> str:
        try:
            args = json.loads(raw_args or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments must be a JSON object")
        except ValueError as e:
            result.tool_calls.append(ToolCall(name=name, input={"_raw": raw_args}, error=f"Invalid JSON: {e}"))
            return f"Error: arguments were not valid JSON ({e}). Call {name} again with a JSON object."
        call = ToolCall(name=name, input=args)
        result.tool_calls.append(call)
        if name == "send_message":
            text = args.get("text")
            if self.event and not self.event.mentioned \
                    and not any(c.name not in ("send_message",) and not c.by_runner for c in result.tool_calls[:-1]):
                # Nobody asked: small talk gets no reply. Real alerts come with a tool call (a check or change).
                call.error = ("You weren't @mentioned and haven't checked or changed anything, so this is small talk: "
                              "don't reply. End the turn.")
                return f"Error: {call.error}"
            if any(SequenceMatcher(None, m["text"], text or "").ratio() > 0.8 for m in result.outbox):
                # The no-thinking follow-up sometimes re-sends what it just sent, slightly reworded.
                call.error = "Not sent: you already sent nearly the same message this turn. End the turn."
                return f"Error: {call.error}"
            if not text:
                call.error = "`text` is required"
                return f"Error: {call.error}"
            result.outbox.append({"to": "group", "text": text})
            call.result = {"sent": True}
            return json.dumps(call.result)
        if name == "set_payment_handle":
            return self._set_payment_handle(args, call)
        if name == "add_member":
            # The chat adapter adds people when they first @mention the bot. The model never sees chat ids, so a
            # call from it invents one (live: "mia here!" made a second Mia).
            call.error = ("People are added automatically the first time they @mention you, so everyone who has "
                          "messaged you is already in trip_state members. Nothing was changed. If someone's missing, "
                          "ask them to say hi with @tripbot.")
            return f"Error: {call.error}"
        changes_lodging = name == "update_trip" and "lodging" in (args.get("changes") or {})
        if (name in PLAN_TOOLS or changes_lodging) and self.event and not self.event.mentioned:
            call.error = ("You weren't @mentioned, so don't change the plan or the ideas list. Nothing was changed. "
                          "End the turn.")
            return f"Error: {call.error}"
        if name == "save_idea" and not args.get("remove") and self.sender_id:
            args.setdefault("suggested_by", self.sender_id)  # the model never has to say who suggested it
        self._same_time_guard(name, args)
        blocked = (self._trip_guard(name, args) or self._payer_guard(name, args) or self._leader_guard(name, args)
                   or self._opt_out_guard(name, args) or self._refund_guard(name) or self._remove_guard(name, args))
        if blocked:
            call.error = blocked
            return f"Error: {blocked}"
        try:
            call.result = dispatch(self.backend, name, args)
        except ToolError as e:
            call.error = str(e)
            return f"Error: {e}"
        mutation = is_mutation(name, args)
        self.mutated = self.mutated or mutation
        summary = self.backend.summary(self.trip_id)
        enrich(call.result, args, summary)
        if mutation and isinstance(call.result, dict) and "next_step" not in call.result and name not in BUDGET_CHECK_AFTER:
            call.result["next_step"] = REPLY_HINT
        if name in BUDGET_CHECK_AFTER:
            self._attach_budget_warnings(name, call.result, summary, result)
        if name == "record_refund":
            self._attach_paid_back(call.result, summary)
        return json.dumps(call.result, default=str)

    def _deliver_as_message(self, text: str, result: TurnResult) -> None:
        text = text.replace("**", "")  # GroupMe shows markdown as-is; the model drops it in send_message too
        args = json.dumps({"text": text, "last": True})
        call_id = f"runner-{len(self.history)}"
        self.history[-1] = {"role": "assistant", "content": "", "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": "send_message", "arguments": args}}]}
        content = self._run_tool("send_message", args, result)
        self.history.append({"role": "tool", "tool_call_id": call_id, "content": content})

    def _set_payment_handle(self, args: dict, call: ToolCall) -> str:
        """Saved through add_member, which updates the member with this chat user id. Keyed on the sender's
        chat id, so people can only change their own handle."""
        handle = (args.get("handle") or "").strip()
        chat_id = self.event.chat_user_id if self.event else None
        if not handle or not chat_id:
            call.error = ("Can't save a handle here: it only works for the sender, from the group chat." if handle
                          else "`handle` is required")
            return f"Error: {call.error}"
        try:
            call.result = dispatch(self.backend, "add_member",
                                   {"trip_id": self.trip_id, "chat_user_id": chat_id, "name": "", "payment_handle": handle})
        except ToolError as e:
            call.error = str(e)
            return f"Error: {e}"
        call.result = {"saved": True, "person_id": call.result.get("person_id"), "handle": handle}
        return json.dumps(call.result)

    def _attach_paid_back(self, out: dict, summary: dict) -> None:
        """People who already paid the payer back have money coming back now; the model must tell them."""
        payer = out.get("payer")
        senders = sorted({e["paid_by"] for e in self.backend.get_trip(trip_id=self.trip_id)["expenses"]
                          if e["category"] == "SETTLEMENT" and payer in (e.get("shares") or {})})
        if senders:
            names = {m["id"]: m["name"] for m in summary["members"]}
            out["already_paid_back"] = senders
            out["next_step"] = (f"{', '.join(names.get(s, s) for s in senders)} already paid {names.get(payer, payer)} back, "
                                "so their money changes now: after get_balances, tell each of them in the group (@mention "
                                "them) who will pay them (or who they pay) and how much, from the settle-up lines.")

    def _attach_budget_warnings(self, name: str, out: dict, summary: dict, result: TurnResult) -> None:
        """Check everyone affected and add `budget_warnings` ({person_id: [warnings]})."""
        if name == "remove_member":
            people = [m["id"] for m in summary["members"] if m["active"]]
        else:
            people = list(out.get("shares") or out.get("per_person") or (out.get("expense") or {}).get("shares") or {})
        warnings = {}
        for pid in people:  # everyone affected, as specs.md asks; people without a budget just return no warnings
            args = {"trip_id": self.trip_id, "person_id": pid}
            check = ToolCall(name="get_budget_status", input=args, by_runner=True)
            result.tool_calls.append(check)
            try:
                check.result = dispatch(self.backend, "get_budget_status", args)
            except ToolError as e:
                check.error = str(e)
                continue
            if check.result.get("warnings"):
                warnings[pid] = check.result["warnings"]
        out["budget_warnings"] = warnings
        out["next_step"] = (
            f"Budgets were checked automatically. In the group, @mention each person in budget_warnings "
            f"({', '.join(warnings)}) with their warning." if warnings
            else "Budgets were checked automatically: no warnings, so don't mention budgets.") + " " + REPLY_HINT

    def handle(self, event: ChatEvent) -> TurnResult:
        result = TurnResult()
        self.sender_id = event.sender_id
        self.event = event
        self.mutated = False
        self.history.append({"role": "user", "content": self._event_text(event)})
        result.photo_seconds = round(self.photo_seconds, 2)
        self._trim_history()
        nudged = False
        fast = False
        for _ in range(config.MAX_TOOL_ROUNDS):
            started = time.monotonic()
            resp = self._call(thinking=False if fast else None)
            choice = resp.choices[0]
            msg = choice.message
            result.stop_reason = choice.finish_reason
            tool_calls = msg.tool_calls or []
            if resp.usage:
                result.usage.append({**resp.usage.model_dump(), "seconds": round(time.monotonic() - started, 2),
                                     "thinking": self.enable_thinking and not fast,
                                     "tools": [tc.function.name for tc in tool_calls]})
            assistant = {"role": "assistant", "content": msg.content or ""}
            if tool_calls:
                assistant["tool_calls"] = [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in tool_calls]
            self.history.append(assistant)
            if msg.content and msg.content.strip():
                result.stray_text.append(msg.content)
            if not tool_calls:
                text = (msg.content or "").strip()
                if config.DELIVER_STRAY and text and not result.outbox and event.mentioned and _reads_as_reply(text):
                    # Live evals: on a turn someone asked for, plain text with nothing sent yet was the reply itself
                    # nearly every time (the nudge below got the same words back, ~2 s later). Send it as if it had
                    # come through send_message, history included, so a "Confirm?" still counts next turn.
                    result.stray_text.remove(msg.content)
                    self._deliver_as_message(text, result)
                    result.stop_reason = "stray_delivered"
                    break
                # Text written outside send_message is never delivered. Rather than guessing whether it
                # was meant to be sent, remind the model once to send it properly.
                if msg.content and msg.content.strip() and not nudged and not result.outbox:
                    nudged = True
                    self.history.append({"role": "user", "content": UNDELIVERED_NOTE})
                    continue
                break
            sent_before = len(result.outbox)
            for tc in tool_calls:
                content = self._run_tool(tc.function.name, tc.function.arguments, result)
                self.history.append({"role": "tool", "tool_call_id": tc.id, "content": content})
            only_messages = all(tc.function.name == "send_message" for tc in tool_calls)
            if config.END_ON_LAST and only_messages and len(result.outbox) > sent_before \
                    and len(result.outbox) - sent_before == len(tool_calls) and any(_is_last(tc) for tc in tool_calls):
                # The model said this was its last step and every message went out: skip the follow-up call
                # (~1.5 s), which would only have said "done".
                result.stop_reason = "last_message"
                break
            # Messages are usually the last step, so the next call only needs to say "done" or send
            # anything left: no thinking needed for that.
            fast = config.FAST_FOLLOWUP and only_messages
        else:
            result.stop_reason = "max_tool_rounds"
        return result


# Notes to itself rather than to the group ("No reply needed", "Posted ✅", "I'll call send_message").
NOT_A_REPLY = re.compile(r"^(no (reply|message|response)|nothing to|staying quiet|posted|sent|done\.?$)|send_message|\btool\b"
                         r"|\bthe (user|sender)\b", re.I)


def _reads_as_reply(text: str) -> bool:
    return len(text) >= 12 and not NOT_A_REPLY.search(text)


def _is_last(tc) -> bool:
    try:
        return json.loads(tc.function.arguments or "{}").get("last") is True
    except (ValueError, AttributeError):
        return False


def _day_of(time_text: str) -> date | None:
    """The date at the start of an event time like "2027-03-10T12:00 (Wednesday)"."""
    try:
        return date.fromisoformat(time_text[:10])
    except ValueError:
        return None
