"""Django settings. Secrets and deployment values come from environment variables (see .env.example)."""

import os
import sys
from pathlib import Path

import dj_database_url

from agent.env import load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env()  # repo-root .env (gitignored); added by Romir for local keys
# Under pytest, never touch the live setup that .env points at: Django would build its test database
# on Supabase (and leave "test_postgres" behind), and every API call would 403 on the real agent token.
# Settings load before any conftest runs, so this has to live here.
TESTING = "pytest" in sys.modules

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or ("dev-only-insecure-key" if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError("Set DJANGO_SECRET_KEY when DJANGO_DEBUG=0")
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
# The trip page proxies /accounts/ and /api/me/ to Django (web/next.config.ts), so the sign-in
# cookie lives on the page's domain. Build URLs (e.g. Google's callback) from the host the browser
# used. Only safe behind that proxy; the host is still checked against ALLOWED_HOSTS.
USE_X_FORWARDED_HOST = os.environ.get("DJANGO_USE_X_FORWARDED_HOST", "1") == "1"
# A hosted trip page (https) posts sign-in forms through that proxy: trust its origin, and its
# https scheme from the tunnel's X-Forwarded-Proto so the Google callback URL is https too.
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]
if os.environ.get("DJANGO_TRUST_FORWARDED_PROTO") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Shared secret the agent sends as "Authorization: Bearer <token>" on /api/tools and /api/trips.
AGENT_API_TOKEN = "dev-agent-token" if TESTING else os.environ.get("AGENT_API_TOKEN") or ("dev-agent-token" if DEBUG else None)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "trips",
    "bot",
    "accounts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]
if not DEBUG:  # hosted: serve the admin's CSS/JS from STATIC_ROOT (no separate file server); locally runserver does it
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

# Sign-in is Google only (django-allauth), no passwords. Credentials come from a
# Google Cloud OAuth client; see docs/google-signin.md.
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
SOCIALACCOUNT_ONLY = True
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
ACCOUNT_EMAIL_VERIFICATION = "none"  # Google already verified the email
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APPS": [{
            "client_id": os.environ.get("GOOGLE_CLIENT_ID", ""),
            "secret": os.environ.get("GOOGLE_CLIENT_SECRET", ""),
            "key": "",
        }],
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online"},
    },
}
# Where people land after signing in: the trip page.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")
LOGIN_REDIRECT_URL = FRONTEND_URL
ACCOUNT_LOGOUT_REDIRECT_URL = FRONTEND_URL
LINK_CODE_MINUTES = 15

ROOT_URLCONF = "tripapi.urls"
WSGI_APPLICATION = "tripapi.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    # backend/templates: our look for allauth's pages (sign-in errors and the like), ahead of allauth's own.
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "accounts.context_processors.site",
    ]},
}]

# SQLite locally; set DATABASE_URL (e.g. the Supabase Postgres connection string) to switch.
# Hosted (Render), connections are kept for 60 s instead of reopened on every request.
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"} if TESTING
             else dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=0 if DEBUG else 60,
                                         conn_health_checks=True)}

# GroupMe bot. The callback URL to register with GroupMe is
# https://<host>/groupme/callback/<GROUPME_CALLBACK_SECRET>.
GROUPME_CALLBACK_SECRET = os.environ.get("GROUPME_CALLBACK_SECRET", "")
# "Add a trip" on the site (accounts/new_trip.py): the GroupMe app's client id (dev.groupme.com/applications,
# callback URL <FRONTEND_URL>/accounts/groupme/callback), and the address GroupMe reaches this backend at,
# for the new bot's callback (https://<host>/groupme/callback/<GROUPME_CALLBACK_SECRET>).
GROUPME_CLIENT_ID = os.environ.get("GROUPME_CLIENT_ID", "")
BACKEND_PUBLIC_URL = os.environ.get("BACKEND_PUBLIC_URL", "").rstrip("/")
BOT_MENTION = os.environ.get("BOT_MENTION", "@tripbot")
BOT_FORWARD_ALL = os.environ.get("BOT_FORWARD_ALL", "0") == "1"  # also send un-mentioned messages to the agent
BOT_INLINE = os.environ.get("BOT_INLINE", "0") == "1"  # 1 = run the agent inside the webhook request (tests)
# Chat times ("remind me at 9am") are the group's local time. One zone for now; per trip needs a Trip field.
BOT_TIME_ZONE = os.environ.get("BOT_TIME_ZONE", "America/New_York")
# The server posts due reminders on a background thread this often (seconds); 0 turns it off (use cron instead).
BOT_REMINDER_EVERY_S = int(os.environ.get("BOT_REMINDER_EVERY_S", "60"))

# The bot's and Add a trip's info lines, and every 500's traceback, to the server's output (errors
# vanish otherwise when DEBUG is off).
# Every logger here hides GroupMe access tokens (tripapi/log_filters.py): "django.server" is the request log,
# which would otherwise print the token in /accounts/groupme/callback?access_token=...
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"redact": {"()": "tripapi.log_filters.RedactTokens"}},
    "formatters": {"django.server": {"()": "django.utils.log.ServerFormatter",
                                     "format": "[{server_time}] {message}", "style": "{"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "filters": ["redact"]},
        "django.server": {"class": "logging.StreamHandler", "formatter": "django.server", "filters": ["redact"]},
    },
    "loggers": {
        "bot": {"handlers": ["console"], "level": "INFO", "filters": ["redact"]},
        "accounts": {"handlers": ["console"], "level": "INFO", "filters": ["redact"]},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False, "filters": ["redact"]},
        "django.server": {"handlers": ["django.server"], "level": "INFO", "propagate": False, "filters": ["redact"]},
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # collectstatic writes here on deploy (render.yaml)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
