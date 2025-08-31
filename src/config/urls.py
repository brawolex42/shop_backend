from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from .views import home

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", home, name="home"),
    path("catalog/", include("catalog.urls")),
    path("orders/", include("orders.urls")),
    path("accounts-extras/", include("accounts_extras.urls")),
    path("payments/", include("payments.urls")),  # ← новое
    # logout по POST
    path("accounts/", include("django.contrib.auth.urls")),
    path("i18n/", include("django.conf.urls.i18n")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
