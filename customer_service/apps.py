from django.apps import AppConfig


class CustomerServiceConfig(AppConfig):
    # Stable module identifier for the Portal registry.
    name = "customer_service"
    label = "customer_service"
    verbose_name = "Customer service files"
    default_auto_field = "django.db.models.BigAutoField"
