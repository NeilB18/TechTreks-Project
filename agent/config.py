"""Agent settings. Change the model or endpoint here only."""

import os

from agent.env import load_env

load_env()

# Qwen via Alibaba Cloud Model Studio's OpenAI-compatible API.
MODEL = "qwen3.8-flash"
# Qwen3 thinking mode (tool_choice must stay "auto" while it's on). Thinking is most of the reply time,
# so it can be switched off (QWEN_THINKING=0) or capped (QWEN_THINKING_BUDGET=<tokens>).
ENABLE_THINKING = os.environ.get("QWEN_THINKING", "1") != "0"
THINKING_BUDGET = int(os.environ["QWEN_THINKING_BUDGET"]) if os.environ.get("QWEN_THINKING_BUDGET") else None
# After a reply that only sends messages, the next call (usually just "done", sometimes a remaining message)
# runs with thinking off: ~1.5s instead of ~8s. Ending the turn there instead dropped messages in the eval.
FAST_FOLLOWUP = os.environ.get("QWEN_FAST_FOLLOWUP", "1") != "0"
# send_message(last=true) ends the turn right there, without the follow-up call above (QWEN_END_ON_LAST=0 turns it off).
END_ON_LAST = os.environ.get("QWEN_END_ON_LAST", "1") != "0"
# On a turn someone asked for, plain text with nothing sent yet goes out as the reply instead of a nudge and another
# model call (QWEN_DELIVER_STRAY=0 turns it off).
DELIVER_STRAY = os.environ.get("QWEN_DELIVER_STRAY", "1") != "0"
MAX_TOOL_ROUNDS = 15  # model calls per incoming chat message
# The bot keeps one conversation per trip for the whole trip. Only the last turns are sent, and only the
# newest message keeps its <trip_state> (older copies are stale), so a reply's cost doesn't grow with the trip.
HISTORY_TURNS = int(os.environ.get("AGENT_HISTORY_TURNS", "12"))
REQUEST_TIMEOUT_S = 90  # per model call
# The website, for the trip page link the bot posts (<TRIP_PAGE_URL>/t/<share_token>). Falls back to
# FRONTEND_URL (the site sign-in sends people back to), so a live bot never posts a localhost link when
# only that one is set; the web dev server is the last resort.
TRIP_PAGE_URL = (os.environ.get("TRIP_PAGE_URL") or os.environ.get("FRONTEND_URL") or "http://localhost:3000").rstrip("/")

# API keys only work on the endpoint of the region they were created in (the team key is
# Singapore). QWEN_BASE_URL is that endpoint: "<API Host from Workspace Management>/compatible-mode/v1".
API_KEY_ENV = "DASHSCOPE_API_KEY"


def base_url() -> str:
    url = os.environ.get("QWEN_BASE_URL")
    if not url:
        raise RuntimeError("Set QWEN_BASE_URL in .env (Model Studio Workspace Management -> API Host)")
    return url


