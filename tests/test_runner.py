"""The runner's tool loop, with a scripted stand-in for the Qwen client (no API calls)."""

import json
from types import SimpleNamespace as NS

from agent.runner import ChatEvent, TripAgent
from agent.scenarios import load_scenarios, make_backend


def tool_call(id, name, args):
    return NS(id=id, type="function",
              function=NS(name=name, arguments=args if isinstance(args, str) else json.dumps(args)))


def response(finish_reason, content=None, *tool_calls):
    msg = NS(content=content, tool_calls=list(tool_calls) or None)
    return NS(choices=[NS(message=msg, finish_reason=finish_reason)],
              usage=NS(model_dump=lambda: {"prompt_tokens": 1, "completion_tokens": 1}))


class ScriptedClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        self.requests.append({**kw, "messages": list(kw["messages"])})
        return self.responses.pop(0)


def test_tool_loop_runs_tools_and_delivers_messages():
    scn = next(s for s in load_scenarios() if s.get("example") == "4a")
    backend = make_backend(scn)
    client = ScriptedClient([
        response("tool_calls", "Logging it.",
                 tool_call("t1", "log_expense", {
                     "trip_id": "miami", "paid_by": "mia", "amount": 12000, "currency": "USD",
                     "description": "Dinner", "category": "FOOD", "split_with": ["aarav", "mia"]}),
                 tool_call("t2", "send_message", {"text": ""}),
                 tool_call("t3", "get_balances", "{not json")),
        response("tool_calls", None,
                 tool_call("t4", "send_message", {"to": "group", "text": "Logged $60 each"})),
        response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot dinner $120 split with everyone except Jake"))

    model_calls = [c for c in r.tool_calls if not c.by_runner]  # the runner also checks budgets after log_expense
    assert [c.name for c in model_calls] == ["log_expense", "send_message", "get_balances", "send_message"]
    assert model_calls[1].error  # an empty message goes back to the model as an error
    assert "Invalid JSON" in model_calls[2].error
    assert r.outbox == [{"to": "group", "text": "Logged $60 each"}]
    assert r.stray_text == ["Logging it."]
    assert len(backend.trips["miami"].expenses) == 1

    first = client.requests[0]
    assert first["model"] == "qwen3.8-flash"
    assert first["extra_body"] == {"enable_thinking": True}
    assert first["tool_choice"] == "auto"  # thinking mode rejects "required"/object
    assert first["messages"][0]["role"] == "system"
    assert "<trip_state>" in first["messages"][1]["content"]
    second = client.requests[1]["messages"]
    assert second[2]["tool_calls"][0]["id"] == "t1"
    assert [m["tool_call_id"] for m in second[3:6]] == ["t1", "t2", "t3"]
    assert second[4]["content"].startswith("Error:")


def test_history_carries_across_turns():
    scn = next(s for s in load_scenarios() if s.get("example") == "9")
    client = ScriptedClient([response("stop", ""), response("stop", "")])
    agent = TripAgent(make_backend(scn), "miami", client=client)
    agent.handle(ChatEvent(sender_id="aarav", text="@tripbot got $150 back"))
    before = list(agent.history)
    agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yep"))
    assert agent.history[1:len(before)] == before[1:]
    sent = client.requests[1]["messages"]
    assert len(sent) == 4  # system + user + assistant + user
    # Only the newest message carries the trip state; the earlier one keeps just its event.
    assert sent[1]["content"].startswith("<event>") and "$150 back" in sent[1]["content"]
    assert sent[3]["content"].startswith("<trip_state>")


def test_history_keeps_only_the_last_turns(monkeypatch):
    from agent import config
    monkeypatch.setattr(config, "HISTORY_TURNS", 3)
    client = ScriptedClient([response("stop", "") for _ in range(5)])
    agent = TripAgent(engine(), "miami", client=client)
    for n in range(5):
        agent.handle(ChatEvent(sender_id="jake", text=f"@tripbot message {n}"))
    events = [m["content"] for m in agent.history if m["role"] == "user"]
    assert len(events) == 3 and "message 2" in events[0] and "message 4" in events[-1]
    assert sum("<trip_state>" in e for e in events) == 1


def test_reply_written_as_plain_text_is_sent_without_another_call():
    scn = next(s for s in load_scenarios() if s.get("example") == "4a")
    client = ScriptedClient([response("stop", "Logged! **$60** each.")])
    agent = TripAgent(make_backend(scn), "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot dinner"))
    assert r.outbox == [{"to": "group", "text": "Logged! $60 each."}]
    assert len(client.requests) == 1 and r.stray_text == []
    # Stored as a send_message call, so a question in it counts as "asked" on the next turn.
    assert agent.history[-2]["tool_calls"][0]["function"]["name"] == "send_message"
    assert agent.history[-1] == {"role": "tool", "tool_call_id": agent.history[-2]["tool_calls"][0]["id"],
                                 "content": '{"sent": true}'}


def test_note_to_itself_is_not_sent():
    scn = next(s for s in load_scenarios() if s.get("example") == "4a")
    client = ScriptedClient([response("stop", "No reply needed, that's small talk."), response("stop", "")])
    agent = TripAgent(make_backend(scn), "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot lol"))
    assert r.outbox == []


def test_undelivered_text_gets_one_reminder(monkeypatch):
    monkeypatch.setattr("agent.config.DELIVER_STRAY", False)
    scn = next(s for s in load_scenarios() if s.get("example") == "4a")
    client = ScriptedClient([
        response("stop", "Logged! $60 each."),
        response("tool_calls", None, tool_call("t1", "send_message", {"to": "group", "text": "Logged! $60 each."})),
        response("stop", "done"),
    ])
    agent = TripAgent(make_backend(scn), "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot dinner"))
    assert r.outbox == [{"to": "group", "text": "Logged! $60 each."}]
    assert len(client.requests) == 3  # reminded once, never twice
    assert client.requests[1]["messages"][-1]["content"].startswith("[runner]")


DINNER_TRIP = {
    "trip": {"id": "miami", "name": "Miami", "base_currency": "USD", "leader": "aarav"},
    "members": [{"id": "aarav", "name": "Aarav", "handle": "@aarav-venmo"},
                {"id": "jake", "name": "Jake", "handle": "@jake-venmo"},
                {"id": "mia", "name": "Mia", "handle": "@mia-venmo"}],
    "budgets": {"mia": {"total": 90000, "limits": {"FOOD": 15000}}},
    "expenses": [{"id": "e1", "paid_by": "aarav", "amount": 12000, "description": "Dinner", "category": "FOOD",
                  "split_with": ["aarav", "jake", "mia"]}],
}


def engine():
    from agent.backend.core.engine import TripEngine
    b = TripEngine()
    b.load_seed(DINNER_TRIP)
    return b


def test_edits_deletes_refunds_need_a_message_from_the_payer():
    backend = engine()
    edit = {"expense_id": "e1", "requested_by": "jake", "changes": {"amount": 15000}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "edit_expense", edit)), response("stop", ""),
        response("tool_calls", None, tool_call("t2", "edit_expense", edit)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot dinner was $150"))
    assert "Only aarav" in r.tool_calls[0].error
    assert backend.trips["miami"].expenses[0].amount_cents == 12000  # unchanged
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yep"))
    assert r.tool_calls[0].error is None
    assert backend.trips["miami"].expenses[0].amount_cents == 15000


def test_results_get_chat_ready_amounts_and_automatic_budget_checks():
    backend = engine()
    tacos = {"trip_id": "miami", "paid_by": "jake", "amount": 33000, "currency": "USD", "description": "Tacos",
             "category": "FOOD", "split_with": ["aarav", "jake", "mia"]}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "log_expense", tacos),
                 tool_call("t2", "get_balances", {"trip_id": "miami"})),
        response("stop", ""),
    ])
    r = TripAgent(backend, "miami", client=client).handle(ChatEvent(sender_id="jake", text="@tripbot tacos $330"))
    logged = r.tool_calls[0].result
    assert logged["display"]["amount"] == "$330" and logged["display"]["shares"]["mia"] == "$110"
    assert logged["display"]["pay_to"] == "Jake (@jake-venmo)"
    # Everyone in the split is checked; only Mia has a budget: $40 dinner + $110 tacos uses her whole $150 food limit.
    checks = [c for c in r.tool_calls if c.by_runner]
    assert sorted(c.input["person_id"] for c in checks) == ["aarav", "jake", "mia"]
    assert list(logged["budget_warnings"]) == ["mia"] and "mia" in logged["next_step"]
    balances = next(c for c in r.tool_calls if c.name == "get_balances").result
    assert all(line.count(" pays ") == 1 for line in balances["lines"])
    assert any(line.startswith("Aarav pays Jake") and line.endswith("@jake-venmo") for line in balances["lines"])


def test_unmentioned_small_talk_cant_be_answered():
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "send_message", {"to": "group", "text": "😂 so fun"})),
        response("stop", ""),
    ])
    r = TripAgent(engine(), "miami", client=client).handle(
        ChatEvent(sender_id="jake", text="lol that boat was fun", mentioned=False))
    assert r.outbox == [] and "small talk" in r.tool_calls[0].error


def test_planning_needs_a_mention_and_ideas_record_who_asked():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "destination": "Miami"}})
    idea = {"trip_id": "miami", "name": "Wynwood Walls"}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "save_idea", idea)), response("stop", ""),
        response("tool_calls", None, tool_call("t2", "save_idea", idea)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="jake", text="we should do wynwood walls", mentioned=False))
    assert "weren't @mentioned" in r.tool_calls[0].error and backend.summary("miami")["ideas"] == []
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot add wynwood walls"))
    assert r.tool_calls[0].result["idea"]["suggested_by"] == "jake"


def test_removing_an_important_activity_waits_for_a_confirmation():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "destination": "Miami"}})
    boat = backend.add_activity(trip_id="miami", name="Boat tour", start="2027-03-15T14:00", important=True)
    beach = backend.add_activity(trip_id="miami", name="Beach day", start="2027-03-16")
    remove = lambda aid: tool_call("t", "remove_activity", {"trip_id": "miami", "activity_id": aid})  # noqa: E731
    client = ScriptedClient([
        response("tool_calls", None, remove(boat["activity_id"]), remove(beach["activity_id"]),
                 tool_call("m", "send_message", {"text": "Removed the beach day. Remove the boat tour too? Confirm?"})),
        response("stop", ""),
        response("tool_calls", None, remove(boat["activity_id"])), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot drop the boat tour and the beach day"))
    assert "marked important" in r.tool_calls[0].error and r.tool_calls[1].result["removed"]
    assert [a["name"] for a in backend.summary("miami")["activities"]] == ["Boat tour"]
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yes"))
    assert r.tool_calls[0].result["removed"] and backend.summary("miami")["activities"] == []


def test_two_plans_at_the_same_time_wait_for_a_yes():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "destination": "Miami"}})
    backend.add_activity(trip_id="miami", name="Wynwood Walls", start="2027-03-15T12:00")
    boat = tool_call("t", "add_activity", {"trip_id": "miami", "name": "Boat tour", "start": "2027-03-15T12:00",
                                           "confirm_same_time": True})
    client = ScriptedClient([
        # The model claims a yes nobody gave: the clash comes back instead, and it asks.
        response("tool_calls", None, boat,
                 tool_call("m", "send_message", {"text": "Wynwood Walls is already at 12pm Monday. Add it then too?"})),
        response("stop", ""),
        response("tool_calls", None, boat), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot boat tour monday at noon"))
    assert r.tool_calls[0].result["same_time_as"] and len(backend.summary("miami")["activities"]) == 1
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot yes both"))
    assert r.tool_calls[0].result["created"] is not False and len(backend.summary("miami")["activities"]) == 2


def test_lodging_only_changes_on_a_mention():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "destination": "Miami"}})
    stay = {"trip_id": "miami", "changes": {"lodging": "Freehand Miami"}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "update_trip", stay)), response("stop", ""),
        response("tool_calls", None, tool_call("t2", "update_trip", stay)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="jake", text="we're at the freehand btw", mentioned=False))
    assert "weren't @mentioned" in r.tool_calls[0].error and backend.summary("miami")["trip"]["lodging"] is None
    agent.handle(ChatEvent(sender_id="jake", text="@tripbot we're staying at the freehand"))
    assert backend.summary("miami")["trip"]["lodging"] == "Freehand Miami"


def test_refund_tells_the_model_who_already_paid_back():
    backend = engine()
    backend.record_payback(trip_id="miami", from_person="jake", to_person="aarav", amount=4000, currency="USD")
    refund = {"expense_id": "e1", "amount": 6000, "currency": "USD"}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t0", "send_message", {"to": "group", "text": "$60 refund on Dinner? Confirm?"})),
        response("stop", ""),
        response("tool_calls", None, tool_call("t1", "record_refund", refund)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    agent.handle(ChatEvent(sender_id="aarav", text="@tripbot got $60 back on dinner"))
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yes"))
    out = r.tool_calls[0].result
    assert out["already_paid_back"] == ["jake"] and "Jake already paid Aarav back" in out["next_step"]


def test_refund_waits_for_a_confirmation_even_from_the_payer():
    backend = engine()
    refund = {"expense_id": "e1", "amount": 6000, "currency": "USD"}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "record_refund", refund)),
        response("tool_calls", None, tool_call("t2", "send_message", {"to": "group", "text": "$60 back on Dinner. Confirm?"})),
        response("stop", ""),
        response("tool_calls", None, tool_call("t3", "record_refund", refund)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot got $60 back on dinner"))
    assert "confirmation first" in r.tool_calls[0].error
    assert not backend.trips["miami"].refunds
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yep"))
    assert r.tool_calls[0].error is None and len(backend.trips["miami"].refunds) == 1


def test_call_after_messages_runs_without_thinking():
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "get_balances", {"trip_id": "miami"})),
        response("tool_calls", None, tool_call("t2", "send_message", {"to": "group", "text": "All square"})),
        response("tool_calls", None, tool_call("t3", "send_message", {"text": "@Mia you're all paid up too"})),
        response("stop", ""),
    ])
    r = TripAgent(engine(), "miami", client=client).handle(ChatEvent(sender_id="jake", text="@tripbot balances?"))
    assert [m["text"] for m in r.outbox] == ["All square", "@Mia you're all paid up too"]  # the follow-up can still send
    thinking = [req["extra_body"]["enable_thinking"] for req in client.requests]
    assert thinking == [True, True, False, False]


def test_budget_numbers_go_in_the_group():
    budget = {"trip_id": "miami", "person_id": "mia", "total": 60000, "limits": {"FOOD": 8000}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "set_budget", budget)),
        response("tool_calls", None, tool_call("t2", "send_message", {"text": "Saved: $600 total, $80 on food"})),
        response("stop", ""),
    ])
    r = TripAgent(engine(), "miami", client=client).handle(
        ChatEvent(sender_id="mia", text="@tripbot set my budget to $600, max $80 on food"))
    assert r.tool_calls[1].error is None  # budgets are shared with the trip
    assert r.outbox == [{"to": "group", "text": "Saved: $600 total, $80 on food"}]


def test_people_can_save_their_own_payment_handle_only():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({"trip": {"id": "miami", "name": "Miami"},
                       "members": [{"id": "mia", "name": "Mia", "chat_user_id": "222"},
                                   {"id": "jake", "name": "Jake", "chat_user_id": "333"}]})
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "set_payment_handle", {"handle": "@mia-v"})), response("stop", ""),
        response("tool_calls", None, tool_call("t2", "set_payment_handle", {"handle": "@nope"})), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot my venmo is @mia-v", chat_user_id="222"))
    assert r.tool_calls[0].result == {"saved": True, "person_id": "mia", "handle": "@mia-v"}
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot set mia's venmo to @nope"))  # no chat id known
    assert r.tool_calls[0].error
    members = {m["id"]: m for m in backend.summary("miami")["members"]}
    assert members["mia"]["handle"] == "@mia-v" and members["mia"]["name"] == "Mia" and not members["jake"]["handle"]


def test_model_cant_add_members_with_made_up_chat_ids():
    backend = engine()
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "add_member", {"trip_id": "miami", "chat_user_id": "mia", "name": "Mia"})),
        response("stop", ""),
    ])
    r = TripAgent(backend, "miami", client=client).handle(ChatEvent(sender_id="mia", text="@tripbot mia here!"))
    assert "added automatically" in r.tool_calls[0].error
    assert [m["id"] for m in backend.summary("miami")["members"]].count("mia") == 1
    assert len(backend.summary("miami")["members"]) == 3


def test_decisions_routed_to_the_leader_need_the_leaders_message():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "start_date": "2027-03-14", "end_date": "2027-03-18",
                                              "leader_approval": ["member_changes", "trip_changes"]}})
    dates = {"trip_id": "miami", "changes": {"start_date": "2027-03-16", "end_date": "2027-03-20"}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "update_trip", dates),
                 tool_call("t2", "remove_member", {"trip_id": "miami", "person_id": "mia"}),
                 tool_call("t3", "update_trip", {"trip_id": "miami", "changes": {"name": "Miami 2027"}})),
        response("stop", ""),
        response("tool_calls", None, tool_call("t4", "update_trip", dates)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot push it to the 16th, and I'm out"))
    assert "routed this to the leader (aarav)" in r.tool_calls[0].error
    assert "routed this to the leader" in r.tool_calls[1].error
    assert r.tool_calls[2].error is None  # renaming isn't a trip change
    trip = backend.summary("miami")["trip"]
    assert trip["start_date"] == "2027-03-14" and len(backend.summary("miami")["members"]) == 3
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot approved"))
    assert r.tool_calls[0].error is None and backend.summary("miami")["trip"]["start_date"] == "2027-03-16"


def test_only_the_leader_sets_the_group_budget_even_when_nothing_is_routed():
    from agent.backend.core.engine import TripEngine
    backend = TripEngine()
    backend.load_seed({**DINNER_TRIP, "trip": {**DINNER_TRIP["trip"], "leader_approval": []}})
    budget = {"trip_id": "miami", "changes": {"group_budget": 40000}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "update_trip", budget)), response("stop", ""),
        response("tool_calls", None, tool_call("t2", "update_trip", budget)), response("stop", ""),
    ])
    agent = TripAgent(backend, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="mia", text="@tripbot set the group budget to $400 each"))
    assert "only the leader (aarav) sets the group budget" in r.tool_calls[0].error
    assert backend.summary("miami")["trip"]["group_budget_cents"] is None
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot group budget $400 each"))
    assert r.tool_calls[0].error is None and backend.summary("miami")["trip"]["group_budget_cents"] == 40000


def test_refund_confirmation_can_be_asked_without_a_question_mark():
    client = ScriptedClient([
        response("tool_calls", None,
                 tool_call("t1", "send_message", {"to": "group", "text": "$60 back on Dinner, $20 each. Confirm and I'll log it."})),
        response("stop", ""),
        response("tool_calls", None, tool_call("t2", "record_refund", {"expense_id": "e1", "amount": 6000, "currency": "USD"})),
        response("stop", ""),
    ])
    agent = TripAgent(engine(), "miami", client=client)
    agent.handle(ChatEvent(sender_id="aarav", text="@tripbot got $60 back on dinner"))
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot yep"))
    assert r.tool_calls[0].error is None


def test_event_spells_out_the_week_and_near_duplicates_are_dropped():
    client = ScriptedClient([
        response("tool_calls", None,
                 tool_call("t1", "send_message", {"to": "group", "text": "Reminder set for Friday Mar 12 ✅"}),
                 tool_call("t2", "send_message", {"to": "group", "text": "Reminder set for Friday, Mar 12 ✅"})),
        response("stop", ""),
    ])
    r = TripAgent(engine(), "miami", client=client).handle(
        ChatEvent(sender_id="aarav", text="@tripbot remind everyone by Friday", time="2027-03-10T12:00"))
    event = client.requests[0]["messages"][-1]["content"]
    assert "calendar: Wed 2027-03-10 (today), Thu 2027-03-11, Fri 2027-03-12, Sat 2027-03-13" in event
    assert len(r.outbox) == 1 and "nearly the same" in r.tool_calls[1].error



def test_tool_calls_stay_on_this_chats_trip():
    backend = engine()
    backend.load_seed({
        "trip": {"id": "cancun", "name": "Cancun", "base_currency": "USD"},
        "members": [{"id": "aarav", "name": "Aarav"}, {"id": "zoe", "name": "Zoe"}],
        "expenses": [{"id": "e9", "paid_by": "aarav", "amount": 5000, "description": "Taxi", "category": "TRANSPORT",
                      "split_with": ["aarav", "zoe"]}],
    })
    dinner = {"paid_by": "aarav", "amount": 3000, "currency": "USD", "description": "Tacos", "category": "FOOD",
              "split_with": ["aarav", "mia"]}
    client = ScriptedClient([
        response("tool_calls", None,
                 tool_call("t1", "delete_expense", {"expense_id": "e9", "requested_by": "aarav"}),
                 tool_call("t2", "log_expense", {**dinner, "trip_id": "cancun"}),
                 tool_call("t3", "log_expense", dinner)),
        response("stop", ""),
    ])
    r = TripAgent(backend, "miami", client=client).handle(
        ChatEvent(sender_id="aarav", text="@tripbot delete the cancun taxi, and tacos $30 with mia"))
    assert "No expense 'e9' on this trip" in r.tool_calls[0].error  # ids from another trip don't resolve
    assert "only see and change its own trip" in r.tool_calls[1].error
    assert r.tool_calls[2].error is None and r.tool_calls[2].input["trip_id"] == "miami"  # filled in
    assert [e.id for e in backend.trips["cancun"].expenses] == ["e9"]
    assert len(backend.trips["miami"].expenses) == 2


def test_opted_out_person_in_exact_amounts_is_asked_first():
    from agent.backend.core.engine import TripEngine
    b = TripEngine()
    b.load_seed({**DINNER_TRIP, "exclusions": [["jake", "DRINKS"]]})
    args = {"paid_by": "aarav", "amount": 9000, "currency": "USD", "description": "Bar tab", "category": "DRINKS",
            "exact_amounts": {"aarav": 4000, "mia": 3000, "jake": 2000}}
    client = ScriptedClient([
        response("tool_calls", None, tool_call("t1", "log_expense", args)),
        response("tool_calls", None, tool_call("t2", "send_message", {"text": "@Jake include you?", "last": True})),
    ])
    agent = TripAgent(b, "miami", client=client)
    r = agent.handle(ChatEvent(sender_id="aarav", text="@tripbot bar tab $90, I had $40, Mia $30, Jake $20"))
    assert "opted out of DRINKS" in r.tool_calls[0].error
    assert len(b.get_trip(trip_id="miami")["expenses"]) == 1  # nothing logged
    # Once they're asked, and with override_opt_outs, it goes through.
    client.responses += [
        response("tool_calls", None, tool_call("t3", "log_expense", {**args, "override_opt_outs": ["jake"]})),
        response("tool_calls", None, tool_call("t4", "send_message", {"text": "Logged", "last": True})),
    ]
    r = agent.handle(ChatEvent(sender_id="jake", text="@tripbot yes include me"))
    assert r.tool_calls[0].error is None
    assert len(b.get_trip(trip_id="miami")["expenses"]) == 2


def test_receipt_numbers_given_as_text():
    from agent.photos import describe
    assert describe({"is_receipt": True, "merchant": "Bar", "total": "$115.57"}) == "receipt from Bar: total $115.57"
    assert "EUR 86.40" in describe({"is_receipt": True, "currency": "EUR", "total": "86,40"})
    assert "couldn't be read" in describe({"is_receipt": False, "what_it_shows": "an unreadable receipt"})
