"""Test-project URLs. The Portal will mount customer_service under its own prefix."""
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="customer_service:home", permanent=False)),
    # TODO-PORTAL: sign-in belongs to the Portal. This is a stand-in for local testing only.
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("customer-service/", include("customer_service.urls")),
]
