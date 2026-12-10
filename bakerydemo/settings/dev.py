from .base import *  # noqa: F403, F401

DEBUG = True

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# WAGTAILADMIN_BASE_URL required for notification emails (Wagtail 3.0: BASE_URL 에서 이름이 바뀜)
WAGTAILADMIN_BASE_URL = 'http://localhost:8000'

ALLOWED_HOSTS = ['*']
