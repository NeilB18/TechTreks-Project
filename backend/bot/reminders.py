"""Reminders: post the ones that are due, in the group's local time (BOT_TIME_ZONE).

The bot's server checks once a minute on a background thread (see BotConfig.ready), so a reminder set in chat
goes out without a separate cron job. `manage.py send_due_reminders` runs the same check by hand or from cron.
"""

import logging
import os
import sys
import threading
import time

from django.db import close_old_connections

from agent.backend.core.engine import parse_time
from bot import groupme
from bot.models import GroupChat
from bot.services import local_now
from trips.models import Person, Reminder, Trip
from trips.services import load_trip

log = logging.getLogger(__name__)
_started = False
_lock = threading.Lock()


def send_due() -> int:
    """Post every reminder that's due; returns how many went out."""
    now = parse_time(local_now(), "now")
    sent = 0
    for row in Trip.objects.filter(reminders__sent=False).distinct():
        chat = GroupChat.objects.filter(trip=row).first()
        if chat is None:
            continue
        for r in load_trip(row.id).reminders:
            if not r.is_due(now):
                continue
            # Everything goes to the group; a reminder for some people tags them.
            if r.audience == "all":
                text = f"⏰ Reminder: {r.message}"
            else:
                names = Person.objects.filter(trip=row, person_id__in=[p.id for p in r.audience]) \
                    .order_by("person_id").values_list("name", flat=True)
                text = f"⏰ Reminder for {', '.join('@' + n for n in names)}: {r.message}"
            try:
                groupme.post_to_group(chat.bot_id, text)
            except Exception:
                # Left unsent, so the next run tries again; one failure doesn't block the others.
                log.exception("Couldn't send reminder %s on trip %s", r.id, row.id)
                continue
            # Only this flag changes, so a concurrent tool call on the trip isn't overwritten.
            Reminder.objects.filter(trip=row, reminder_id=r.id).update(sent=True)
            sent += 1
    return sent


def is_server_process(argv: list[str] | None = None, environ=os.environ) -> bool:
    """Only the process that serves the bot checks reminders: not tests, migrations or other commands, and with
    runserver's auto-reloader only the child that actually serves (else every reminder would go out twice)."""
    argv = sys.argv if argv is None else argv
    prog = os.path.basename(argv[0]) if argv else ""
    if "gunicorn" in prog or "uvicorn" in prog:
        return True
    if "runserver" in argv:
        return "--noreload" in argv or environ.get("RUN_MAIN") == "true"
    return False


def _loop(every: int) -> None:
    while True:
        close_old_connections()
        try:
            n = send_due()
            if n:
                log.info("Sent %d reminder(s)", n)
        except Exception:
            log.exception("Reminder check failed; trying again in %ss", every)
        finally:
            close_old_connections()
        time.sleep(every)


def start(every: int) -> bool:
    """Start the once-a-minute check (once per process). Returns whether it started now."""
    global _started
    with _lock:
        if _started or every <= 0:
            return False
        _started = True
    threading.Thread(target=_loop, args=(every,), name="reminders", daemon=True).start()
    log.info("Checking reminders every %ss", every)
    return True
