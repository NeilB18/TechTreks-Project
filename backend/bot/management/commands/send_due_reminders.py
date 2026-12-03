import time

from django.core.management.base import BaseCommand

from bot.reminders import send_due


class Command(BaseCommand):
    help = ("Send reminders whose due_at has passed (in BOT_TIME_ZONE). The bot's server already does this every "
            "minute; this is for cron or a one-off check. --every N keeps checking every N seconds.")

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, default=0, help="check again every N seconds instead of exiting")

    def handle(self, every, **_):
        while True:
            self.stdout.write(f"Sent {send_due()} reminder(s).")
            if not every:
                return
            time.sleep(every)
