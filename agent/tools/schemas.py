"""Qwen function-calling tool definitions (OpenAI format): the 21 backend tools
from specs.md plus set_payment_handle and send_message.

Schemas stick to plain JSON Schema (type, properties, required, items, enum,
description) because Model Studio's docs don't confirm anyOf/oneOf support.
Amounts are integer cents in the given currency. Person ids are the `id` values
in the injected trip summary. Keep inputs in sync with agent/backend/protocol.py
(tests/test_schemas.py checks this). Category and status names come from trip_model/.
"""

from trip_model.activity import SLOTS
from trip_model.category import Category
from trip_model.trip_status import TripStatus

# Spending categories. SETTLEMENT (paybacks) is only created by record_payback.
CATEGORY = {"type": "string", "enum": [c.name for c in Category if c != Category.SETTLEMENT]}
CENTS = {"type": "integer", "minimum": 0,
         "description": "Integer cents (1/100 of the currency): $120 -> 12000, MX$1,800 -> 180000, $33.50 -> 3350"}
PERSON = {"type": "string", "description": "Person id from the trip summary"}
PEOPLE = {"type": "array", "items": PERSON}
CURRENCY = {"type": "string", "description": "ISO 4217 code, e.g. USD, MXN, EUR"}
TRIP_ID = {"type": "string"}
ISO_DATE = {"type": "string", "description": "ISO date, e.g. 2027-03-16"}


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"type": "function",
            "function": {"name": name, "description": description,
                         "parameters": {"type": "object", "properties": properties, "required": required}}}


SPLIT_FIELDS = {
    "split_with": {**PEOPLE, "description": "Equal split among these people. Leftover cents go to people in id order. People who opted out of this category are removed automatically and listed in auto_excluded."},
    "exact_amounts": {"type": "object", "additionalProperties": CENTS,
                      "description": "person_id -> cents in the expense currency. Must sum to amount. Use instead of split_with."},
    "percentages": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0},
                    "description": "person_id -> percent of this expense, e.g. {\"aarav\": 40, \"jake\": 30, \"mia\": 30}. Must sum to 100. Use instead of split_with."},
    "exclude": {**PEOPLE, "description": "People to leave out of split_with for this expense only (e.g. 'everyone except Jake')."},
    "override_opt_outs": {**PEOPLE, "description": "Only after the person confirmed: include them even though they opted out of this category."},
}

BACKEND_TOOL_SCHEMAS = [
    # ------------------------------------------------------------- expenses
    _tool("log_expense",
          "Log a payment and split it. Call right away once payer, amount, currency and who it's for are clear; "
          "if who it's for is unclear, or the currency symbol is ambiguous, ask instead. The payer does not have to be in the split. "
          "Stores the original amount and the base-currency amount with the FX rate. Pass exactly one of split_with, exact_amounts or percentages. "
          "Returns expense_id, shares (what each person owes for it, base-currency cents; use these in confirmations), "
          "splits (net change per person: + is owed, - owes; sums to 0) and auto_excluded, plus display (chat-ready amounts) and "
          "budget_warnings ({person_id: [warnings]}: @mention each person with theirs in the group). Paybacks go through record_payback instead.",
          {"trip_id": TRIP_ID, "paid_by": PERSON, "amount": {**CENTS, "description": "Total in `currency`, in cents"},
           "currency": CURRENCY, "description": {"type": "string"}, "category": CATEGORY,
           **SPLIT_FIELDS,
           "source_message": {"type": "string", "description": "The chat message this came from"}},
          ["trip_id", "paid_by", "amount", "currency", "description", "category"]),
    _tool("edit_expense",
          "Change an expense's amount, currency, category, description, payer or split. Any member can ask, "
          "but only call this after the payer has confirmed in chat.",
          {"expense_id": {"type": "string"}, "requested_by": PERSON,
           "changes": {"type": "object", "properties": {
               "amount": CENTS, "currency": CURRENCY, "description": {"type": "string"}, "category": CATEGORY,
               "paid_by": PERSON, **SPLIT_FIELDS}}},
          ["expense_id", "requested_by", "changes"]),
    _tool("delete_expense",
          "Remove a wrongly logged expense. Any member can ask, but only call this after the payer has confirmed in chat.",
          {"expense_id": {"type": "string"}, "requested_by": PERSON},
          ["expense_id", "requested_by"]),
    _tool("record_refund",
          "Record money returned on an expense. Only the original payer reports refunds. It's a big change: "
          "show the per-person effect and get confirmation (and the leader's, if refunds_deletes is in leader_approval) before calling. "
          "Refund is shared in the same ratio as the original split.",
          {"expense_id": {"type": "string"}, "amount": CENTS, "currency": CURRENCY, "note": {"type": "string"}},
          ["expense_id", "amount", "currency"]),
    _tool("record_payback",
          "Record that someone paid someone back outside the app (Venmo, Zelle, cash). Only call once the payment really happened: "
          "the sender says they paid, or the receiver confirms. Lowers what they owe; it's not spending and doesn't count toward budgets.",
          {"trip_id": TRIP_ID, "from_person": PERSON, "to_person": PERSON,
           "amount": {**CENTS, "description": "Amount paid in `currency`, in cents"}, "currency": CURRENCY},
          ["trip_id", "from_person", "to_person", "amount", "currency"]),
    # ------------------------------------------------------ trip & members
    _tool("add_member", "Add someone to the trip.",
          {"trip_id": TRIP_ID, "chat_user_id": {"type": "string"}, "name": {"type": "string"},
           "payment_handle": {"type": "string", "description": "e.g. @name-venmo"}},
          ["trip_id", "chat_user_id", "name"]),
    _tool("remove_member",
          "Drop someone from the trip. Only after the person confirmed they're out (and the leader approved, if member_changes is in leader_approval). "
          "Past splits stay (they still owe); they come off future splits and activities.",
          {"trip_id": TRIP_ID, "person_id": PERSON},
          ["trip_id", "person_id"]),
    _tool("update_trip",
          "Change trip settings. Changing destination, dates, status, base currency or group budget needs confirmation "
          "(the leader's, if trip_changes is in leader_approval). A date change returns activities now outside the trip; "
          "a group_budget change returns members_below_group_budget so you can tell the group who's below it.",
          {"trip_id": TRIP_ID, "changes": {"type": "object", "properties": {
              "name": {"type": "string"}, "destination": {"type": "string"},
              "start_date": ISO_DATE, "end_date": ISO_DATE, "base_currency": CURRENCY,
              "status": {"type": "string", "enum": [s.name for s in TripStatus]},
              "target_break": {"type": "string"},
              "group_budget": {**CENTS, "description": "Per-person cents the leader set for the group"},
              "leader_id": PERSON,
              "leader_approval": {"type": "array", "items": {"type": "string", "enum": [
                  "trip_changes", "member_changes", "refunds_deletes"]}},
              "auto_log_mode": {"type": "string"},
              "lodging": {"type": "string", "description": "Where the group is staying, as they wrote it: a hotel name "
                          "or street address. Saved as given. Empty string clears it. No confirmation needed."},
              "theme": {"type": "string", "enum": ["sunset", "night_swim", "campfire", "snow", "desert"],
                        "description": "The trip page's look. Set it whenever you set the destination: sunset for "
                        "a beach or coast, night_swim for a city, campfire for mountains or outdoors, snow for a ski "
                        "trip or winter in the mountains, desert for the desert, Las Vegas, the Southwest or a road "
                        "trip. No confirmation needed, and don't mention it in the chat."}}}},
          ["trip_id", "changes"]),
    _tool("set_budget",
          "Set a person's budget for this trip: total plus optional per-category limits. Everyone on the trip can see budgets.",
          {"trip_id": TRIP_ID, "person_id": PERSON, "total": CENTS,
           "limits": {"type": "object", "additionalProperties": CENTS,
                      "description": "Category -> cents, e.g. {\"DRINKS\": 10000}"}},
          ["trip_id", "person_id", "total"]),
    _tool("set_exclusion",
          "Opt a person out of a whole category (e.g. not drinking -> DRINKS), or back in with remove=true. "
          "Per-expense exclusions go through `exclude` on log_expense instead.",
          {"trip_id": TRIP_ID, "person_id": PERSON, "category": CATEGORY,
           "remove": {"type": "boolean", "description": "true to opt back in"}},
          ["trip_id", "person_id", "category"]),
    # ------------------------------------------------------------ planning
    # The trip's calendar: only what the group tells you. You never suggest or look up places.
    _tool("add_activity",
          "Add one plan, or edit one by passing activity_id. With day and nothing else, it's on that day with no time. "
          "Pass slot only when they named a part of the day (\"Saturday lunch\"), or start with a clock time when they "
          "gave one (\"Saturday 2pm\" -> 2027-03-13T14:00). Any number of plans can share a slot. Editing with day moves "
          "it to that day and keeps its time or slot. If another plan is at exactly that clock time, nothing is saved "
          "(same_time_as): ask if they're sure, and on a yes call again with confirm_same_time: true. "
          "Pass idea_id to put an idea from the ideas list on a day; it leaves the list.",
          {"trip_id": TRIP_ID, "activity_id": {"type": "string"}, "name": {"type": "string"},
           "day": {**ISO_DATE, "description": "The date it's on"},
           "slot": {"type": "string", "enum": list(SLOTS),
                    "description": "Only when they named a part of the day; leave out otherwise"},
           "idea_id": {"type": "string", "description": "An idea from the ideas list"},
           "location": {"type": "string"},
           "start": {"type": "string", "description": "ISO datetime when they gave a clock time"},
           "end": {"type": "string"}, "est_cost_cents": CENTS,
           "cost_is_per_person": {"type": "boolean", "description": "false if est_cost_cents is the group total"},
           "attendees": PEOPLE, "important": {"type": "boolean"}, "booking_url": {"type": "string"},
           "expense_id": {"type": "string", "description": "Link to the expense once it's paid"},
           "confirm_same_time": {"type": "boolean",
                                 "description": "Only after the person said yes to two plans at the same time"}},
          ["trip_id"]),
    _tool("remove_activity",
          "Remove a saved activity. Small change: do it and confirm, unless it's linked to an expense or marked important, "
          "then ask the group first. One that came from the ideas list goes back on it (back_on_ideas). A linked expense stays logged.",
          {"trip_id": TRIP_ID, "activity_id": {"type": "string"}},
          ["trip_id", "activity_id"]),
    _tool("save_idea",
          "The ideas list: things the group wants to do but hasn't put on a day. Save one when someone asks you to add "
          "something without a day, or remove one (remove=true with idea_id or name; anyone on the trip can). Up to 20 ideas.",
          {"trip_id": TRIP_ID, "name": {"type": "string", "description": "What they called it"},
           "est_cost_cents": {**CENTS, "description": "Per person, only if they said a price"},
           "idea_id": {"type": "string", "description": "To remove an idea"},
           "remove": {"type": "boolean"},
           "suggested_by": {**PERSON, "description": "Filled in for you: the person who asked"}},
          ["trip_id"]),
    _tool("create_poll", "Start a group vote (destination, dates, activities).",
          {"trip_id": TRIP_ID, "question": {"type": "string"},
           "options": {"type": "array", "items": {"type": "string"}, "minItems": 2},
           "closes_at": {"type": "string", "description": "ISO datetime"}},
          ["trip_id", "question", "options"]),
    _tool("vote_poll", "Record someone's vote from a chat reply.",
          {"poll_id": {"type": "string"}, "person_id": PERSON, "option": {"type": "string"}},
          ["poll_id", "person_id", "option"]),
    _tool("close_poll",
          "Close a poll and get the winner. Post the result, then ask before applying it with update_trip.",
          {"poll_id": {"type": "string"}},
          ["poll_id"]),
    _tool("create_reminder", "Schedule a reminder, e.g. 'pay the Airbnb by Friday'.",
          {"trip_id": TRIP_ID, "message": {"type": "string"},
           "due_at": {"type": "string", "description": "ISO datetime"},
           "audience": {**PEOPLE, "description": "Person ids, or [\"all\"] for everyone"}},
          ["trip_id", "message", "due_at", "audience"]),
    # ------------------------------------------------ money info & reads
    _tool("get_balances",
          "Each person's net balance (+ is owed, - owes) and suggested_payments: the fewest-ish payments that settle everyone up, "
          "netted across the group, with the receiver's payment handle. Someone may be told to pay a person other than the one who paid for their stuff. "
          "Safe to share in the group.",
          {"trip_id": TRIP_ID}, ["trip_id"]),
    _tool("get_budget_status",
          "One person's budget: total, spent (their split shares, not what they paid), planned activity costs, remaining, and warnings. "
          "Warnings come from category limits only (under 10% of a limit left, counting planned activities). "
          "Budgets are shared with the trip, so this can go in the group. "
          "Use it when someone asks how a budget is doing. After expenses, refunds and dropouts the runner already "
          "checks everyone affected and adds budget_warnings to the result.",
          {"trip_id": TRIP_ID, "person_id": PERSON}, ["trip_id", "person_id"]),
    _tool("convert_currency", "Convert an amount between currencies.",
          {"amount": CENTS, "from": CURRENCY, "to": CURRENCY}, ["amount", "from", "to"]),
    _tool("get_trip",
          "Full trip state beyond the summary: every expense with shares, splits and refunds, polls with votes, reminders, the ideas list, and everyone's budget (total and category limits).",
          {"trip_id": TRIP_ID}, ["trip_id"]),
]

# Handled by the runner / chat adapter, not the backend.
SEND_MESSAGE = _tool(
    "send_message",
    "The only way to talk: posts in the group chat. Tag people with @Name when a message is for them.",
    {"text": {"type": "string"},
     "last": {"type": "boolean", "description": "true if this is the last thing you do this turn (the usual case): "
              "the turn ends once it's sent. Leave it out if you still have messages to send or tools to call."}},
    ["text"])

SET_PAYMENT_HANDLE = _tool(
    "set_payment_handle",
    "Save the sender's own payment handle (Venmo, Zelle, Cash App), shown in settle-up lines. Only for the person "
    "who sent the message; nobody can set someone else's.",
    {"handle": {"type": "string", "description": "e.g. @mia-venmo, or \"Zelle: 555-0100\""}},
    ["handle"])

ALL_TOOLS = BACKEND_TOOL_SCHEMAS + [SET_PAYMENT_HANDLE, SEND_MESSAGE]
