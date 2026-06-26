"""
Django settings for dms_backend project.
"""

import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-your-secret-key-here')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# =========================
# ALLOWED HOSTS - UPDATED with PC IP
# =========================
ALLOWED_HOSTS = [
    'localhost',
    '127.0.0.1',
    '192.168.0.112',  # PC IP address for mobile connection
    '10.0.2.2',       # Android emulator
    '10.242.13.212', # Another PC IP for testing
    '192.168.0.143', # Another PC IP for testing
    '10.237.27.212', # Another PC IP for testing
    '192.168.1.216', # Another PC IP for testing
]


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party apps
    'rest_framework',
    'corsheaders',
    'drf_yasg',
    'rest_framework_simplejwt',
    'django_celery_beat',
    
    # Local apps
    'apps.core',
    'apps.trading',
    'apps.engagement',
    'apps.management',
    'apps.ussd',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'dms_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'dms_backend.wsgi.application'


# =========================
# DATABASE CONFIGURATION
# =========================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'microlevy_db',
        'USER': 'microlevy_user',
        'PASSWORD': 'admin@2025',
        'HOST': 'localhost',
        'PORT': '5433',
    }
}


# =========================
# EMAIL CONFIGURATION (DMS SYSTEM)
# =========================
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'digitalmicrolevysystem@gmail.com'
EMAIL_HOST_PASSWORD = 'xcdbyqeovovgtfuy'
DEFAULT_FROM_EMAIL = 'DMS <digitalmicrolevysystem@gmail.com>'


# =========================
# AUTHENTICATION
# =========================
AUTH_USER_MODEL = 'core.User'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# =========================
# INTERNATIONALIZATION
# =========================
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Dar_es_Salaam'
USE_I18N = True
USE_TZ = True


# =========================
# STATIC & MEDIA FILES
# =========================
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')


# =========================
# DEFAULT PRIMARY KEY FIELD TYPE
# =========================
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# =========================
# CORS CONFIGURATION (for React Native & React Web) - UPDATED
# =========================
# Allow all origins for development (simpler)
CORS_ALLOW_ALL_ORIGINS = True

# Also specify allowed origins explicitly
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8081",
    "http://localhost:8001",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8081",
    "http://127.0.0.1:8001",
    "http://10.0.2.2:3000",
    "http://10.0.2.2:8081",
    "http://10.0.2.2:8001",
    "http://192.168.0.112:3000",
    "http://192.168.0.112:8081",
    "http://192.168.0.112:8001",
    "http://10.242.13.212:8001",
    "http://192.168.0.143:8001",
    "http://10.237.27.212:8001",
    "http://192.168.1.216:8001",
]

CORS_ALLOW_CREDENTIALS = True

CORS_ALLOW_METHODS = [
    'DELETE',
    'GET',
    'OPTIONS',
    'PATCH',
    'POST',
    'PUT',
]

CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]


# =========================
# REST FRAMEWORK CONFIGURATION
# =========================
# settings.py - Update REST_FRAMEWORK section

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': (
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
        'apps.core.renderers.PDFRenderer',  # ✅ ADD THIS LINE
    ),
    'DEFAULT_PARSER_CLASSES': (
        'rest_framework.parsers.JSONParser',
        'rest_framework.parsers.MultiPartParser',
        'rest_framework.parsers.FormParser',
    ),
    'DEFAULT_CONTENT_NEGOTIATION_CLASS': 'rest_framework.negotiation.DefaultContentNegotiation',
    'UNICODE_JSON': True,
    'COERCE_DECIMAL_TO_STRING': True,
}


# =========================
# JWT CONFIGURATION
# =========================
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}


# =========================
# LEVYPESA CONFIGURATION
# =========================
LEVYPESA_CONFIG = {
    'BASE_URL': 'http://127.0.0.1:8000',  # Sahihi!  # Levypesa is on port 8000
    'CLIENT_ID': 'LP_CID_3EE05800',
    'API_KEY': 'lp_sk_xuIkLeC5_koRD6nRpMDm2NWOsFfTEejRTpuyB_awDZo',
    'SECRET_KEY': 'T-lCWMdqIf0_qmhd-ahd-taYd9r_tG6sYd3K9v60z6PMRdwOOedpk31QphTp12vzlueFBaxbyzds_1rOc2m5fw',
    'CALLBACK_URL': 'http://192.168.1.216:8001/api/v1/payment/callback/',  # DMS callback on port 8001
    'TEST_MODE': False,  # Set to False to use real connection
}

# =========================
# SMS CONFIGURATION (Africa's Talking)
# =========================
SMS_CONFIG = {
    'PROVIDER': os.getenv('SMS_PROVIDER', 'africastalking'),
    'API_KEY': os.getenv('SMS_API_KEY', ''),
    'USERNAME': os.getenv('SMS_USERNAME', 'sandbox'),
    'SENDER_ID': os.getenv('SMS_SENDER_ID', 'DMS'),
}


# =========================
# CELERY CONFIGURATION
# =========================
CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
CELERY_RESULT_BACKEND = os.getenv('REDIS_URL', 'redis://localhost:6379')
CELERY_ACCEPT_CONTENT = ['application/json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Africa/Dar_es_Salaam'
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'


# =========================
# LOGGING CONFIGURATION
# =========================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {asctime} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'logs', 'dms.log'),
            'formatter': 'verbose',
        },
        'payment_file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'logs', 'payment.log'),
            'formatter': 'verbose',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
        'apps.trading': {
            'handlers': ['payment_file', 'console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}


# =========================
# SYSTEM CONFIGURATION (No wallet - Levy only)
# =========================
DECLARATION_START_DAY = 25
DECLARATION_END_DAY = 30
GRACE_DAYS = 5
PENALTY_PERCENTAGE = 10
DEFAULT_PAYMENT_MODE = 'daily'


# =========================
# LEVY CATEGORIES (Golden Rule)
# =========================
LEVY_CATEGORIES = {
    'A': {
        'daily_minimum': 500,
        'percentage': 1,
        'min_daily_sales': 3000,
        'max_daily_sales': 5000,
        'description': 'Fruits, vegetables, small items'
    },
    'B': {
        'daily_minimum': 1000,
        'percentage': 2,
        'min_daily_sales': 8000,
        'max_daily_sales': 10000,
        'description': 'Clothes, phone accessories, cooked food'
    },
    'C': {
        'daily_minimum': 1500,
        'percentage': 3,
        'min_daily_sales': 15000,
        'max_daily_sales': 30000,
        'description': 'Electronics, furniture, wholesale'
    }
}


# =========================
# OTP CONFIGURATION
# =========================
OTP_EXPIRY_MINUTES = 5
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30


# =========================
# USSD CONFIGURATION
# =========================
USSD_CODE = '*152#'
USSD_PROVIDER = 'africastalking'


# =========================
# APP VERSION
# =========================
APP_VERSION = '1.0.0'
APP_NAME = 'Digital Micro-Levy System'


