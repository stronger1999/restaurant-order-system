from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("menu/", views.menu, name="menu"),
    path("menu/item/<int:item_id>/", views.product_details, name="product_details"),
    path("cart/", views.cart, name="cart"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.my_orders, name="my_orders"),
    path("kitchen/", views.kitchen, name="kitchen"),
    path("kitchen/<int:pk>/", views.manage_order, name="manage_order"),
    path(
        "login/",
        LoginView.as_view(template_name="frontend/login.html"),
        name="customer_login",
    ),
    path("register/", views.customer_register, name="customer_register"),
    path("logout/", LogoutView.as_view(), name="customer_logout"),
]
for action, name in [
    ("add", "add_to_cart"),
    ("increase", "increase_quantity"),
    ("decrease", "decrease_quantity"),
    ("remove", "remove_from_cart"),
]:
    urlpatterns.append(
        path(
            f"cart/{action}/<int:item_id>/",
            views.update_cart,
            {"action": action},
            name=name,
        )
    )
