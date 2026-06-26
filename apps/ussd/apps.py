from django.apps import AppConfig


class UssdConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.ussd'
    label = 'ussd'
    verbose_name = 'USSD Gateway'
    
    def ready(self):
        # Import signals here if needed
        pass