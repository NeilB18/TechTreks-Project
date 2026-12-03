from django.apps import AppConfig
from django.conf import settings


class BotConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "bot"

    def ready(self):
        from bot import reminders
        if reminders.is_server_process():
            reminders.start(settings.BOT_REMINDER_EVERY_S)
