"""ShambaPay settings. Every deploy-specific value comes from the environment."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


DEBUG = env_bool("DEBUG", False)
# Lets a new business create its own account from the sign-in page. Real M-Pesa payouts
# for such a business stay locked until an operator ticks "payouts enabled" in the admin.
ALLOW_SIGNUP = env_bool("ALLOW_SIGNUP", True)
SECRET_KEY = env("SECRET_KEY", "dev-only-insecure-key-change-me" if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY must be set when DEBUG is off")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "corsheaders",
    "apps.accounts",
    "apps.farmers",
    "apps.pricing",
    "apps.deliveries",
    "apps.ledger",
    "apps.payments",
    "apps.lots",
    "apps.notifications",
    "apps.reports",
    "apps.portal",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": dj_database_url.config(
        default=env("DATABASE_URL", "postgres://shambapay:shambapay@localhost:5432/shambapay"),
        conn_max_age=60,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
if env_bool("TESTING", False):
    STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}

REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}
        if env_bool("USE_REDIS_CACHE", False)
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "COERCE_DECIMAL_TO_STRING": True,
    "URL_FORMAT_OVERRIDE": None,  # ?format=csv|pdf is ours, not DRF content negotiation
    "EXCEPTION_HANDLER": "apps.accounts.exceptions.exception_handler",
    "DEFAULT_THROTTLE_RATES": {"portal_otp": "5/hour", "login": "20/minute", "signup": "10/hour"},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "30"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": True,
}

# Celery: payments, SMS and reports run in a worker. Eager mode runs tasks inline
# (tests, or a laptop with no Redis).
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    # Ask Safaricom about payments whose result callback never arrived.
    "check-stuck-payments": {"task": "apps.payments.tasks.check_stuck_payments", "schedule": 300.0},
}

# M-Pesa (Safaricom Daraja B2C). MPESA_PROVIDER=mock simulates Safaricom locally.
MPESA = {
    "PROVIDER": env("MPESA_PROVIDER", "mock"),  # mock | daraja
    "ENVIRONMENT": env("MPESA_ENVIRONMENT", "sandbox"),  # sandbox | production
    "CONSUMER_KEY": env("MPESA_CONSUMER_KEY", ""),
    "CONSUMER_SECRET": env("MPESA_CONSUMER_SECRET", ""),
    "SHORTCODE": env("MPESA_SHORTCODE", "600000"),
    "INITIATOR_NAME": env("MPESA_INITIATOR_NAME", "testapi"),
    "SECURITY_CREDENTIAL": env("MPESA_SECURITY_CREDENTIAL", ""),
    "COMMAND_ID": env("MPESA_COMMAND_ID", "BusinessPayment"),
    "CALLBACK_BASE_URL": env("MPESA_CALLBACK_BASE_URL", "http://localhost:8000"),
    "CALLBACK_TOKEN": env("MPESA_CALLBACK_TOKEN", "dev-callback-token"),
    "MOCK_CALLBACK_DELAY_SECONDS": int(env("MPESA_MOCK_CALLBACK_DELAY_SECONDS", "3")),
    "MAX_PER_TRANSACTION": env("MPESA_MAX_PER_TRANSACTION", "250000.00"),
    "MIN_PER_TRANSACTION": env("MPESA_MIN_PER_TRANSACTION", "10.00"),
    # A payment still "sent" this long after submission gets a Transaction Status Query,
    # repeated every STATUS_CHECK_INTERVAL; after STATUS_CHECK_MAX unanswered checks it is
    # flagged for a person to reconcile against the M-Pesa statement.
    "STATUS_CHECK_AFTER_MINUTES": int(env("MPESA_STATUS_CHECK_AFTER_MINUTES", "15")),
    "STATUS_CHECK_INTERVAL_MINUTES": int(env("MPESA_STATUS_CHECK_INTERVAL_MINUTES", "15")),
    "STATUS_CHECK_MAX": int(env("MPESA_STATUS_CHECK_MAX", "4")),
    # Before a pay run is sent, require an Account Balance answer no older than this that
    # shows enough in the Utility Account (B2C pays from it). Set 0 to switch the check off.
    "BALANCE_MAX_AGE_MINUTES": int(env("MPESA_BALANCE_MAX_AGE_MINUTES", "30")),
    "MOCK_BALANCE": env("MPESA_MOCK_BALANCE", "1000000.00"),
}

# SMS (Africa's Talking). SMS_PROVIDER=console logs messages instead of sending.
SMS = {
    "PROVIDER": env("SMS_PROVIDER", "console"),  # console | africastalking
    "AT_USERNAME": env("AT_USERNAME", "sandbox"),
    "AT_API_KEY": env("AT_API_KEY", ""),
    "AT_SENDER_ID": env("AT_SENDER_ID", ""),
    "AT_ENVIRONMENT": env("AT_ENVIRONMENT", "sandbox"),
    "CALLBACK_TOKEN": env("SMS_CALLBACK_TOKEN", "dev-sms-token"),
}

PORTAL_OTP_TTL_MINUTES = int(env("PORTAL_OTP_TTL_MINUTES", "5"))
PORTAL_TOKEN_MAX_AGE_SECONDS = int(env("PORTAL_TOKEN_MAX_AGE_SECONDS", str(12 * 3600)))

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}

# Error reporting. Off unless SENTRY_DSN is set. Request bodies, cookies and user
# details are not sent: farmer names, phones and IDs must not leave the system.
SENTRY_DSN = env("SENTRY_DSN", "")
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration

    def _scrub(event, hint):
        request = event.get("request") or {}
        for key in ("data", "cookies", "query_string"):
            request.pop(key, None)
        headers = request.get("headers") or {}
        for key in list(headers):
            if key.lower() in ("authorization", "cookie"):
                headers.pop(key)
        event.pop("user", None)
        return event

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT", "development" if DEBUG else "production"),
        integrations=[DjangoIntegration(), CeleryIntegration()],
        traces_sample_rate=float(env("SENTRY_TRACES_SAMPLE_RATE", "0")),
        before_send=_scrub,
    )
