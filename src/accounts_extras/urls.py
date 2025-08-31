from django.urls import path
from . import views

app_name = "accounts_extras"

urlpatterns = [
    path("", views.account_home, name="account_home"),
    path("register/", views.register_choice, name="register_choice"),
    path("register/seller/", views.register_seller, name="register_seller"),
    path("register/buyer/", views.register_buyer, name="register_buyer"),
    path("become/<str:role>/", views.become_role, name="become_role"),

    path("seller/", views.seller_dashboard, name="seller_dashboard"),
    path("buyer/", views.buyer_dashboard, name="buyer_dashboard"),

    # Управление товарами продавца
    path("seller/products/", views.seller_products_list, name="seller_products_list"),
    path("seller/products/new/", views.product_create, name="product_create"),
    path("seller/products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("seller/products/<int:pk>/delete/", views.product_delete, name="product_delete"),
]
