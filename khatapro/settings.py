import os
import sys
import importlib.util
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# =========================================================
# DESKTOP / RUNTIME
# =========================================================
IS_FROZEN = bool(getattr(sys, "frozen", False))

DESKTOP_MODE = IS_FROZEN or (
    os.getenv("DESKTOP_MODE", "False").strip().lower()
    in {"1", "true", "yes", "on"}
)

RUNNING_RUNSERVER = "runserver" in sys.argv
RUNNING_TESTS = "test" in sys.argv

_kp_app_data_dir = os.getenv("KP_APP_DATA_DIR")

if _kp_app_data_dir:
    APP_DATA_DIR = Path(_kp_app_data_dir)
else:
    APP_DATA_DIR = Path(
        os.getenv("LOCALAPPDATA")
        or os.getenv("APPDATA")
        or str(BASE_DIR)
    ) / "Billentra"

DESKTOP_DATA_DIR = APP_DATA_DIR if (IS_FROZEN or DESKTOP_MODE) else BASE_DIR

try:
    DESKTOP_DATA_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    DESKTOP_DATA_DIR = BASE_DIR

# =========================================================
# ENV LOAD
# =========================================================
# Use one canonical dotenv source for every local runtime. Desktop data remains
# the database location when explicitly selected, but it cannot override the
# project configuration with a second .env file.
CANONICAL_ENV_FILE = BASE_DIR / ".env"
if os.environ.get("BILLENTRA_SKIP_DOTENV") != "1":
    load_dotenv(dotenv_path=str(CANONICAL_ENV_FILE), override=False)
# =========================================================
# SECURITY
# =========================================================
DEBUG = os.getenv(
    "DEBUG",
    "False"
).strip().lower() in {"1", "true", "yes", "on"}
# Explicit local-only switch for the signed Shadab gateway demonstration.
# It must be enabled deliberately and is never inferred from the host name.
PAYMENT_DEMO_MODE = os.getenv("PAYMENT_DEMO_MODE", "False").strip().lower() in {"1", "true", "yes", "on"}

SECRET_KEY = (
    os.getenv("DJANGO_SECRET_KEY")
    or "dev-secret-key-please-change"
).strip()

# Enforce fail-closed secret key in Enterprise Production mode
INSECURE_SECRET_KEYS = {
    "dev-secret-key-please-change",
    "your-secret-key-here",
    "replace-me-with-a-real-secret-key",
}
if not DEBUG and not DESKTOP_MODE:
    if not SECRET_KEY or SECRET_KEY in INSECURE_SECRET_KEYS or SECRET_KEY.startswith("django-insecure-") or len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5:
        raise ImproperlyConfigured(
            "Production security violation: A strong, secure DJANGO_SECRET_KEY must be provided via the environment in production (DEBUG=False)."
        )

_otp_bypass_default = "True" if (DEBUG or DESKTOP_MODE) else "False"
OTP_BYPASS = os.getenv("OTP_BYPASS", _otp_bypass_default) == "True"
if not DEBUG and not DESKTOP_MODE and OTP_BYPASS:
    raise ImproperlyConfigured(
        "Production security violation: OTP_BYPASS=True is forbidden when DEBUG=False and DESKTOP_MODE=False."
    )

ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv(
        "ALLOWED_HOSTS",
        "jaistechkhatabooksystem-nken.onrender.com",
    ).split(",")
    if h.strip()
]

if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.getenv("RENDER_EXTERNAL_HOSTNAME"))

# In development or desktop mode, permit local loopback addresses
if (DEBUG or RUNNING_RUNSERVER or DESKTOP_MODE) and "*" not in ALLOWED_HOSTS:
    for _h in ("localhost", "127.0.0.1", "127.0.0.2", "testserver"):
        if _h not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_h)

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")

# Razorpay credentials are kept outside the database so they are never
# exported with application data or accidentally committed with source code.
# Keep the default in test mode; switching to live payments requires an
# explicit RAZORPAY_MODE=live setting and rzp_live_* credentials.
RAZORPAY_MODE = os.getenv("RAZORPAY_MODE", "test").strip().lower()
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()

PARALLEL_API_KEY = os.getenv("PARALLEL_API_KEY", "").strip()
PARALLEL_API_BASE_URL = os.getenv("PARALLEL_API_BASE_URL", "https://api.parallel.ai").rstrip("/")
PARALLEL_API_TIMEOUT_SECONDS = float(os.getenv("PARALLEL_API_TIMEOUT_SECONDS", "20"))
WEB_INTELLIGENCE_RATE_LIMIT = int(os.getenv("WEB_INTELLIGENCE_RATE_LIMIT", "20"))

# =========================================================
# WHATSAPP QR GATEWAY (LOCAL / SELF-HOSTED)
# =========================================================
# Local QR Gateway settings. UltraMsg is handled separately via Settings Center.
# Keep WA_GATEWAY_AUTOSTART False by default (opt-in only).
_raw_gw_url = (
    os.getenv("WA_GATEWAY_BASE_URL")
    or os.getenv("WHATSAPP_GATEWAY_BASE_URL")
    or ""
).strip().rstrip("/")
if _raw_gw_url and "ultramsg.com" in _raw_gw_url.lower():
    # Never route local QR gateway requests to UltraMsg.
    # An invalid .env configuration for QR gateway must fail safely rather than misroute.
    WA_GATEWAY_BASE_URL = ""
elif _raw_gw_url:
    WA_GATEWAY_BASE_URL = _raw_gw_url
else:
    WA_GATEWAY_BASE_URL = "http://127.0.0.1:3100"

# Sourced from either WA_GATEWAY_API_KEY or GATEWAY_API_KEY (matching Node's precedence)
WA_GATEWAY_API_KEY = (
    os.getenv("WA_GATEWAY_API_KEY")
    or os.getenv("GATEWAY_API_KEY")
    or ""
).strip()

WA_SESSION_ID = (os.getenv("WA_SESSION_ID") or "default").strip()
WA_GATEWAY_AUTOSTART = os.getenv("WA_GATEWAY_AUTOSTART", "False").strip().lower() in {
    "1", "true", "yes", "on"
}

# Shiprocket sandbox is fail-closed.  A tenant must opt in and the server must
# explicitly allow the sandbox host; production Shiprocket hosts are rejected.
SHIPROCKET_SANDBOX_ALLOWED_HOSTS = os.getenv("SHIPROCKET_SANDBOX_ALLOWED_HOSTS", "").strip()

# =========================================================
# WEATHER
# =========================================================
# Open-Meteo is used as the default provider. It is free, open-source,
# and requires no API key. Provider can be swapped by changing
# WEATHER_PROVIDER_CLASS and providing a WeatherProvider subclass.
WEATHER_PROVIDER_CLASS = os.getenv(
    "WEATHER_PROVIDER_CLASS",
    "smart_dashboard.weather.providers.openmeteo.OpenMeteoProvider",
)
WEATHER_DEFAULT_LATITUDE = float(os.getenv("WEATHER_DEFAULT_LATITUDE", "26.4499"))
WEATHER_DEFAULT_LONGITUDE = float(os.getenv("WEATHER_DEFAULT_LONGITUDE", "80.3319"))
WEATHER_DEFAULT_LOCATION = os.getenv("WEATHER_DEFAULT_LOCATION", "Kanpur")
WEATHER_CACHE_TTL = int(os.getenv("WEATHER_CACHE_TTL", "900"))  # 15 minutes
WEATHER_MAX_CACHE_AGE_SECONDS = int(os.getenv("WEATHER_MAX_CACHE_AGE_SECONDS", "7200"))  # 2 hours

# =========================================================
# OPTIONAL FEATURES
# =========================================================
LIGHTWEIGHT_DEPLOYMENT = (
    os.getenv("LIGHTWEIGHT_DEPLOYMENT", "")
    .strip()
    .lower()
    in {"1", "true", "yes", "on"}
)

_disable_jazzmin_env = (
    os.getenv("DISABLE_JAZZMIN", "")
    .strip()
    .lower()
    in {"1", "true", "yes", "on"}
)

_has_jazzmin = importlib.util.find_spec("jazzmin") is not None
_enable_jazzmin = _has_jazzmin and not _disable_jazzmin_env

# =========================================================
# INSTALLED APPS
# =========================================================
INSTALLED_APPS = [

    *([] if not _enable_jazzmin else ["jazzmin"]),

    *([] if (DESKTOP_MODE or LIGHTWEIGHT_DEPLOYMENT) else ["daphne"]),

    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sites",

    # Core Packages
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    *([] if (DESKTOP_MODE or LIGHTWEIGHT_DEPLOYMENT)
      else ["allauth.socialaccount.providers.google"]),

    "drf_spectacular",
    "django_filters",
    "widget_tweaks",
    "solo",
    "mathfilters",

    *([] if (DESKTOP_MODE or LIGHTWEIGHT_DEPLOYMENT) else ["channels"]),

    # Main Apps
    "accounts.apps.AccountsConfig",
    "khataapp.apps.KhataappConfig",
    "mobileapi",
    "superapp",
    "commerce.apps.CommerceConfig",
    "ledger.apps.LedgerConfig",
    "billing.apps.BillingConfig",
    "core.apps.CoreConfig",
    "core_settings",
    "products",
    "orders",
    "pos",
    "users",
    "vendors.apps.VendorsConfig",
    "storefront.apps.StorefrontConfig",
    "saas.apps.SaaSConfig",
    "enterprise_control.apps.EnterpriseControlConfig",
    "enterprise_control_center",
    "warehouse",
    "payments",
    "financial_operations.apps.FinancialOperationsConfig",
    "reports",
    "system_mode",
    "ai_engine",
    "web_intelligence",
    "realtime",
    "location.apps.LocationConfig",
    "crm.apps.CrmConfig",
    "event_bus.apps.EventBusConfig",
    "whatsapp.apps.WhatsAppConfig",
    "smart_bi.apps.SmartBIConfig",
    "voice.apps.VoiceConfig",
    "chatbot.apps.ChatbotConfig",
    "distribution.apps.DistributionConfig",
    "notifications.apps.NotificationsConfig",
    "delivery.apps.DeliveryConfig",
    "bank_import.apps.BankImportConfig",
    "leads.apps.LeadsConfig",
    "marketing.apps.MarketingConfig",
    "procurement.apps.ProcurementConfig",
    "content_studio.apps.ContentStudioConfig",
    "video_studio.apps.VideoStudioConfig",
    "digital_card.apps.DigitalCardConfig",
    "analytics.apps.AnalyticsConfig",
    "commission.apps.CommissionConfig",
    "auto_discount.apps.AutoDiscountConfig",
    "ai_ocr.apps.AIOCRConfig",
    "ai_insights.apps.AIInsightsConfig",
    "wallet.apps.WalletConfig",
    "subscription.apps.SubscriptionConfig",
    "hierarchy.apps.HierarchyConfig",
    "validation.apps.ValidationConfig",
    "retail_os.apps.RetailOSConfig",
    "smart_khata.apps.SmartKhataConfig",
    "portal.apps.PortalConfig",
    "printer_config.apps.PrinterConfigConfig",
    "scanner_config.apps.ScannerConfigConfig",
    "sms_center.apps.SMSCenterConfig",
    "rcs_messaging.apps.RCSMessagingConfig",
    "fraud_detection.apps.FraudDetectionConfig",
    "api_integrations.apps.APIIntegrationsConfig",
    "performance.apps.PerformanceConfig",
    "selfcheckout.apps.SelfCheckoutConfig",
    "jaistech_erp.apps.JaisTechERPConfig",
    "smart_dashboard.apps.SmartDashboardConfig",

    # Platform
    "apps.platform.identity.apps.PlatformIdentityConfig",
    "apps.platform.workforce.apps.PlatformWorkforceConfig",
    "apps.platform.core.apps.PlatformCoreConfig",
    "apps.platform.saas_ecosystem.apps.PlatformSaaSEcosystemConfig",
    "apps.platform.tax_compliance.apps.PlatformTaxComplianceConfig",
    "apps.platform.reporting.apps.PlatformReportingConfig",
]

# =========================================================
# AUTH
# =========================================================
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.backends.SafeAllauthAuthenticationBackend",
]

SITE_ID = 1

# =========================================================
# MIDDLEWARE
# =========================================================
MIDDLEWARE = [

    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",

    *([] if (DESKTOP_MODE or RUNNING_RUNSERVER or LIGHTWEIGHT_DEPLOYMENT)
      else ["whitenoise.middleware.WhiteNoiseMiddleware"]),

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",

    "jaistech_erp.middleware.AdminErrorNotificationMiddleware",

    "vendors.middleware.VendorSubdomainMiddleware",
    "saas.middleware.TenantBootstrapMiddleware",

    *(["khatapro.desktop_cache.NoCacheStaticMiddleware"]
      if DESKTOP_MODE else []),

    "core_settings.rate_limit.RateLimitMiddleware",

    *(["accounts.desktop_csrf.DesktopCsrfBypassMiddleware"]
      if DESKTOP_MODE else []),

    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core_settings.locale_middleware.UniversalLocaleMiddleware",

    "allauth.account.middleware.AccountMiddleware",

    "core_settings.jwt_middleware.JWTAuthenticationMiddleware",

    "system_mode.middleware.SystemModeMiddleware",

    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",

    "core_settings.security_headers.SecurityHeadersMiddleware",

    "khataapp.middleware.RestrictAdminMiddleware",
    "core_settings.middleware.FeatureGateMiddleware",
    "core.middleware.PageRuntimeEnforcementMiddleware",
]

# =========================================================
# URLS
# =========================================================
ROOT_URLCONF = "khatapro.urls"

WSGI_APPLICATION = "khatapro.wsgi.application"
ASGI_APPLICATION = "khatapro.asgi.application"

TEST_RUNNER = "khatapro.test_runner.AppOnlyDiscoverRunner"

# =========================================================
# TEMPLATES
# =========================================================
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",

                "accounts.context_processors.erp_role_context",
                "core_settings.context_processors.global_settings",
                "core_settings.experience_mode.experience_mode_context",
                "system_mode.context_processors.system_mode_context",
                "smart_bi.context_processors.festival_context",
                "storefront.context_processors.storefront_nav",
                "storefront.context_processors.user_vendor_switch",
                "storefront.context_processors.storefront_apps",
                "saas.context_processors.tenant_info",
                "saas.context_processors.user_permissions",
                "saas.context_processors.subscription_info",
                "saas.context_processors.feature_flags",
                "core.context_processors.page_runtime_context",
            ],
        },
    },
]

# =========================================================
# DATABASE
# =========================================================
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if DATABASE_URL:

    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            ssl_require=False,
        )
    }

else:

    _default_db = (DESKTOP_DATA_DIR / "db.sqlite3").resolve()
    _appdata_db = (BASE_DIR / "_appdata" / "Billentra" / "db.sqlite3").resolve()
    
    SQLITE_PATH = os.getenv("SQLITE_PATH")
    if not SQLITE_PATH:
        try:
            _appdata_valid = _appdata_db.exists() and _appdata_db.stat().st_size > 0
        except Exception:
            _appdata_valid = False
        try:
            _default_empty = not _default_db.exists() or _default_db.stat().st_size == 0
        except Exception:
            _default_empty = True

        if _appdata_valid and _default_empty:
            SQLITE_PATH = str(_appdata_db)
        else:
            SQLITE_PATH = str(_default_db)

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": SQLITE_PATH,
            "OPTIONS": {
                "timeout": 60
            },
            "CONN_MAX_AGE": 3600 if (
                DESKTOP_MODE or RUNNING_RUNSERVER
            ) else 0,
        }
    }

# =========================================================
# PASSWORD VALIDATION
# =========================================================
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME":
        "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME":
        "django.contrib.auth.password_validation.MinimumLengthValidator"
    },
    {
        "NAME":
        "django.contrib.auth.password_validation.CommonPasswordValidator"
    },
    {
        "NAME":
        "django.contrib.auth.password_validation.NumericPasswordValidator"
    },
]

# =========================================================
# LANGUAGE & LOCALIZATION (I18N / L10N)
# =========================================================
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

from django.utils.translation import gettext_lazy as _

LANGUAGES = [
    ("en", _("English")),
    ("hi", _("Hindi")),
    ("mr", _("Marathi")),
    ("gu", _("Gujarati")),
]

LOCALE_PATHS = [
    BASE_DIR / "locale",
]

# =========================================================
# STATIC / MEDIA
# =========================================================
STATIC_URL = "/static/"
MEDIA_URL = "/media/"

STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# =========================================================
# ABAC ATTRIBUTE WHITELIST EXTENSIONS  (enterprise_control.abac_service)
# =========================================================
# Step 2C-A resolves ABAC attributes through a *strict per-axis whitelist* so a
# rule can never read an arbitrary model attribute.  These three tuples are the
# project's sanctioned way to widen that whitelist: every entry is a plain
# attribute name resolved with ``getattr`` and nothing else.
#
# They exist because the Step 2C-B visual rule builder may only offer attributes
# the evaluator can actually read â€” an attribute the backend refuses to resolve
# would be a rule that silently never passes.
#
# Adding a name here is *safe*: if the concrete record model has no such
# attribute the value resolves to ``None`` and the condition fails closed.  The
# name only becomes readable when the model really carries it.
ABAC_USER_FIELDS = (
    "full_name",
    "designation",
    "company_name",
)

ABAC_RESOURCE_FIELDS = (
    # money
    "amount",
    "total",
    "grand_total",
    "net_amount",
    "subtotal",
    # lifecycle
    "status",
    "order_status",
    "payment_status",
    # relations used by the visual builder
    "customer_id",
    "supplier_id",
    "salesperson_id",
    "warehouse_id",
    "assigned_to_id",
    # dates
    "created_date",
    "due_date",
    # free text
    "reference_number",
)

ABAC_SELLER_FIELDS = (
    "code",
    "city",
    "state",
)

MEDIA_ROOT = DESKTOP_DATA_DIR / "media"

SERVE_STATICFILES = (
    os.getenv("SERVE_STATICFILES", "").strip().lower()
    in {"1", "true", "yes", "on"}
) or DESKTOP_MODE or IS_FROZEN

try:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage"
    },
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if (RUNNING_RUNSERVER or RUNNING_TESTS or DESKTOP_MODE or IS_FROZEN)
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

STATICFILES_STORAGE = STORAGES["staticfiles"]["BACKEND"]

# =========================================================
# REST FRAMEWORK
# =========================================================
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "fastapi_app.auth.drf_auth.FastAPIAccessTokenAuthentication",
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),

    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),

    "DEFAULT_SCHEMA_CLASS":
        "drf_spectacular.openapi.AutoSchema",

    "DEFAULT_PAGINATION_CLASS":
        "rest_framework.pagination.PageNumberPagination",

    "PAGE_SIZE": 20,

    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "EXCEPTION_HANDLER": "core_settings.drf_localization.localized_exception_handler",
}

# =========================================================
# JWT
# =========================================================
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# =========================================================
# SPECTACULAR
# =========================================================
SPECTACULAR_SETTINGS = {
    "TITLE": "Billentra API",
    "DESCRIPTION": "Universal ERP + POS + Billing API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# =========================================================
# CORS
# =========================================================
_raw_cors_allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

if DEBUG or DESKTOP_MODE:
    CORS_ALLOW_ALL_ORIGINS = os.getenv("CORS_ALLOW_ALL_ORIGINS", "True").strip().lower() in {
        "1", "true", "yes", "on"
    }
    CORS_ALLOWED_ORIGINS = _raw_cors_allowed_origins
else:
    # Fail-closed in enterprise production: CORS_ALLOW_ALL_ORIGINS is strictly False unless explicitly forced via env
    CORS_ALLOW_ALL_ORIGINS = os.getenv("CORS_ALLOW_ALL_ORIGINS", "False").strip().lower() in {
        "1", "true", "yes", "on"
    }
    CORS_ALLOWED_ORIGINS = _raw_cors_allowed_origins

CORS_ALLOW_CREDENTIALS = True

# =========================================================
# LOGIN
# =========================================================
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = False

# =========================================================
# GOOGLE LOGIN
# =========================================================
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APP": {
            "client_id": os.getenv("GOOGLE_CLIENT_ID", ""),
            "secret": os.getenv("GOOGLE_SECRET", ""),
            "key": "",
        },
        "SCOPE": ["email", "profile", "openid"],
        "AUTH_PARAMS": {
            "access_type": "online"
        },
    }
}

# =========================================================
# CHANNELS
# =========================================================
REDIS_URL = os.getenv("REDIS_URL", "").strip()

if REDIS_URL:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND":
            "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                "hosts": [REDIS_URL]
            },
        }
    }
else:
    # Production Safety Fail-Safe (Step 73.52):
    # In production (DEBUG=False, non-desktop, non-test), a missing or empty REDIS_URL
    # is a critical deployment violation. It must NOT silently fall back to InMemoryChannelLayer.
    if not DEBUG and not RUNNING_TESTS and not DESKTOP_MODE:
        raise ImproperlyConfigured(
            "Production Channel-Layer violation: REDIS_URL must be configured when running in production (DEBUG=False). "
            "InMemoryChannelLayer cannot route real-time events across independent multi-worker ASGI processes."
        )
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND":
            "channels.layers.InMemoryChannelLayer",
        }
    }

# =========================================================
# SECURITY SETTINGS
# =========================================================
SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https"
)

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

SECURE_SSL_REDIRECT = False

SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "SAMEORIGIN"

CSRF_TRUSTED_ORIGINS = [
    x.strip()
    for x in os.getenv(
        "CSRF_TRUSTED_ORIGINS",
        "https://jaistechkhatabooksystem-nken.onrender.com"
    ).split(",")
    if x.strip()
]

# =========================================================
# SESSION ENGINE
# =========================================================
if DESKTOP_MODE:
    SESSION_ENGINE = (
        "django.contrib.sessions.backends.signed_cookies"
    )

# =========================================================
# EMAIL
# =========================================================
EMAIL_BACKEND = (
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG else
    "django.core.mail.backends.smtp.EmailBackend"
)

EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))

EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")

EMAIL_USE_TLS = True
EMAIL_USE_SSL = False

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "no-reply@example.com"
)

# =========================================================
# OPENAI
# =========================================================
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# =========================================================
# DEFAULT FIELD
# =========================================================
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# =========================================================
# JAZZMIN
# =========================================================
JAZZMIN_SETTINGS = {
    "language_chooser": True,
    "site_title": "Billentra Admin",
    "site_header": "Billentra",
    "site_brand": "Billentra",
    "welcome_sign": "Smart Billing Easy Business",
    "show_sidebar": True,
    "navigation_expanded": True,
    "search_model": [
        "accounts.User",
        "products.Product",
        "billing.BillingInvoice",
        "enterprise_control.DynamicModule",
        "core.EnterpriseSetting",
    ],
    "order_with_respect_to": [
        "accounts",
        "auth",
        "saas",
        "enterprise_control",
        "core",
        "core_settings",
        "superapp",
        "pos",
        "selfcheckout",
        "reports",
        "analytics",
        "api_integrations",
        "billing",
        "products",
        "orders",
        "commerce",
        "vendors",
        "crm",
        "ledger",
        "warehouse",
        "payments",
        "whatsapp",
        "sms_center",
        "notifications",
        "printer_config",
        "scanner_config",
    ],
    "icons": {
        "accounts": "fas fa-users-cog",
        "auth": "fas fa-shield-alt",
        "saas": "fas fa-layer-group",
        "enterprise_control": "fas fa-sliders-h",
        "core": "fas fa-cogs",
        "core_settings": "fas fa-tools",
        "products": "fas fa-boxes",
        "orders": "fas fa-shopping-cart",
        "billing": "fas fa-file-invoice-dollar",
        "pos": "fas fa-cash-register",
        "selfcheckout": "fas fa-qrcode",
        "reports": "fas fa-chart-bar",
        "analytics": "fas fa-chart-line",
        "api_integrations": "fas fa-plug",
        "vendors": "fas fa-store",
        "crm": "fas fa-address-book",
        "warehouse": "fas fa-warehouse",
        "payments": "fas fa-credit-card",
        "whatsapp": "fab fa-whatsapp",
        "sms_center": "fas fa-sms",
        "notifications": "fas fa-bell",
        "printer_config": "fas fa-print",
        "scanner_config": "fas fa-barcode",
        "enterprise_control.DynamicModule": "fas fa-th-large",
        "enterprise_control.Workspace": "fas fa-desktop",
        "enterprise_control.DashboardWidget": "fas fa-chart-pie",
        "enterprise_control.PermissionTemplate": "fas fa-user-lock",
        "enterprise_control.ThemeConfig": "fas fa-palette",
        "core.EnterpriseSetting": "fas fa-toggle-on",
        "core.OfflineSyncBatch": "fas fa-sync",
    },
}

JAZZMIN_UI_TWEAKS = {
    "theme": "default",
    "navbar": "navbar-dark",
    "sidebar": "sidebar-dark-primary",
}

# =========================================================
# LOGGING
# =========================================================
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,

    "formatters": {
        "standard": {
            "format":
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        },
    },

    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },

    "loggers": {
        "django.server": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}

# =========================================================
# PRODUCTION HARDENING & SECURITY (Step 37 Release)
# =========================================================
if not DEBUG and not DESKTOP_MODE:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "True").lower() in ("true", "1", "yes")
    CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "True").lower() in ("true", "1", "yes")
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "False").lower() in ("true", "1", "yes")
    if SECURE_SSL_REDIRECT:
        SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "31536000"))
        SECURE_HSTS_INCLUDE_SUBDOMAINS = True
        SECURE_HSTS_PRELOAD = True
