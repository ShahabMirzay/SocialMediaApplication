import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .settings import *

if not os.environ.get('DJANGO_SECRET_KEY'):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set in production.')

DEBUG = False
ALLOWED_HOSTS = ['socialmediaapp.shahabmirzay.com']
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

DATA_DIR = Path(os.environ['SOCIALMEDIA_DATA_DIR'])
DATABASES['default']['NAME'] = DATA_DIR / 'db.sqlite3'
STATIC_ROOT = DATA_DIR / 'static'
MIDDLEWARE.insert(0, 'SocialMediaApp.request_logging.AccessLogMiddleware')
MIDDLEWARE.insert(2, 'whitenoise.middleware.WhiteNoiseMiddleware')

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
    },
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s %(message)s'},
    },
    'handlers': {
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': DATA_DIR / 'application.log',
            'maxBytes': 5 * 1024 * 1024,
            'backupCount': 3,
            'formatter': 'standard',
            'encoding': 'utf-8',
        },
    },
    'root': {'handlers': ['file'], 'level': 'WARNING'},
    'loggers': {
        'socialmedia.access': {'handlers': ['file'], 'level': 'INFO', 'propagate': False},
        'django.request': {'handlers': ['file'], 'level': 'ERROR', 'propagate': False},
    },
}
