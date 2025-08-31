from typing import Optional
from django.contrib.auth import login, authenticate, get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.utils.translation import gettext as _
from django.http import HttpResponseForbidden
from django.db import transaction

from .forms import SellerRegisterForm, BuyerRegisterForm
from catalog.models import Product
from orders.models import Order
from catalog.forms import ProductForm, ProductImageFormSet

User = get_user_model()


def _ensure_group(user, name: str):
    group, _ = Group.objects.get_or_create(name=name.capitalize())
    user.groups.add(group)

def _grant_roles(user, roles: list[str]):
    for r in roles:
        _ensure_group(user, r)

def _is_seller(user) -> bool:
    return user.groups.filter(name__iexact="Seller").exists()

def _create_user(
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    extra: Optional[dict] = None,
):
    extra = extra or {}
    email = email.strip().lower()
    kwargs = {"email": email}
    field_names = {f.name for f in User._meta.get_fields()}
    if "username" in field_names:
        kwargs["username"] = email.split("@")[0]
    if "first_name" in field_names:
        kwargs["first_name"] = first_name or ""
    if "last_name" in field_names:
        kwargs["last_name"] = last_name or ""
    kwargs |= extra
    user = User.objects.create_user(**kwargs)
    if password:
        user.set_password(password)
        user.save(update_fields=["password"])
    return user


def register_choice(request):
    return render(request, "accounts_extras/register_choice.html", {})

@require_http_methods(["GET", "POST"])
def register_seller(request):
    if request.method == "POST":
        form = SellerRegisterForm(request.POST)
        if form.is_valid():
            user = _create_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("first_name", ""),
                last_name=form.cleaned_data.get("last_name", ""),
                extra={"is_active": True},
            )
            _grant_roles(user, ["seller", "buyer"])
            if hasattr(user, "shop_name") and form.cleaned_data.get("shop_name"):
                setattr(user, "shop_name", form.cleaned_data["shop_name"])
                user.save(update_fields=["shop_name"])
            username_value = getattr(user, User.USERNAME_FIELD, None) or user.get_username()
            auth_user = authenticate(request, **{User.USERNAME_FIELD: username_value}, password=form.cleaned_data["password1"])
            if auth_user:
                login(request, auth_user)
            messages.success(request, _("Аккаунт создан. Вам доступны и покупки, и продажи."))
            return redirect("accounts_extras:account_home")
    else:
        form = SellerRegisterForm()
    return render(request, "accounts_extras/register_seller.html", {"form": form})

@require_http_methods(["GET", "POST"])
def register_buyer(request):
    if request.method == "POST":
        form = BuyerRegisterForm(request.POST)
        if form.is_valid():
            user = _create_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("first_name", ""),
                last_name=form.cleaned_data.get("last_name", ""),
                extra={"is_active": True},
            )
            _grant_roles(user, ["buyer", "seller"])
            if hasattr(user, "phone") and form.cleaned_data.get("phone"):
                setattr(user, "phone", form.cleaned_data["phone"])
                user.save(update_fields=["phone"])
            username_value = getattr(user, User.USERNAME_FIELD, None) or user.get_username()
            auth_user = authenticate(request, **{User.USERNAME_FIELD: username_value}, password=form.cleaned_data["password1"])
            if auth_user:
                login(request, auth_user)
            messages.success(request, _("Аккаунт создан. Вам доступны и покупки, и продажи."))
            return redirect("accounts_extras:account_home")
    else:
        form = BuyerRegisterForm()
    return render(request, "accounts_extras/register_buyer.html", {"form": form})

@login_required
def account_home(request):
    is_seller = request.user.groups.filter(name__iexact="Seller").exists()
    is_buyer = request.user.groups.filter(name__iexact="Buyer").exists()
    return render(request, "accounts_extras/account_home.html", {
        "is_seller": is_seller, "is_buyer": is_buyer,
    })

@login_required
def become_role(request, role: str):
    role = (role or "").lower()
    if role not in {"seller", "buyer"}:
        messages.error(request, _("Неизвестная роль."))
        return redirect("accounts_extras:account_home")
    _grant_roles(request.user, [role])
    messages.success(request, _("Роль добавлена: %s") % role)
    return redirect("accounts_extras:account_home")

@login_required
def seller_dashboard(request):
    products = Product.objects.filter(seller=request.user).order_by("-created_at")
    latest_orders = (
        Order.objects.filter(items__product__seller=request.user)
        .distinct().order_by("-created_at")[:10]
    )
    return render(request, "accounts_extras/seller_dashboard.html", {
        "title": _("Кабинет продавца"),
        "products": products,
        "orders": latest_orders,
    })

@login_required
def buyer_dashboard(request):
    my_orders = Order.objects.filter(buyer=request.user).order_by("-created_at")[:20]
    return render(request, "accounts_extras/buyer_dashboard.html", {
        "title": _("Кабинет покупателя"),
        "orders": my_orders,
    })

# ===== Управление товарами продавца =====

@login_required
def seller_products_list(request):
    if not _is_seller(request.user):
        messages.error(request, _("Доступно только для продавцов."))
        return redirect("accounts_extras:account_home")
    products = Product.objects.filter(seller=request.user).order_by("-created_at")
    return render(request, "accounts_extras/seller_products_list.html", {"products": products})

@login_required
@transaction.atomic
def product_create(request):
    if not _is_seller(request.user):
        messages.error(request, _("Доступно только для продавцов."))
        return redirect("accounts_extras:account_home")

    if request.method == "POST":
        form = ProductForm(request.POST)
        formset = ProductImageFormSet(request.POST, request.FILES)
        if form.is_valid() and formset.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()
            formset.instance = product
            formset.save()
            messages.success(request, _("Товар добавлен."))
            return redirect("accounts_extras:seller_products_list")
    else:
        form = ProductForm()
        formset = ProductImageFormSet()

    return render(request, "accounts_extras/product_form.html", {
        "title": _("Новый товар"),
        "form": form,
        "formset": formset,
        "submit_label": _("Создать"),
    })

@login_required
@transaction.atomic
def product_edit(request, pk: int):
    if not _is_seller(request.user):
        messages.error(request, _("Доступно только для продавцов."))
        return redirect("accounts_extras:account_home")

    product = get_object_or_404(Product, pk=pk)
    if product.seller_id != request.user.id:
        return HttpResponseForbidden("Not your product")

    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        formset = ProductImageFormSet(request.POST, request.FILES, instance=product)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, _("Товар обновлён."))
            return redirect("accounts_extras:seller_products_list")
    else:
        form = ProductForm(instance=product)
        formset = ProductImageFormSet(instance=product)

    return render(request, "accounts_extras/product_form.html", {
        "title": _("Редактирование товара"),
        "form": form,
        "formset": formset,
        "submit_label": _("Сохранить"),
    })

@login_required
@transaction.atomic
def product_delete(request, pk: int):
    if not _is_seller(request.user):
        messages.error(request, _("Доступно только для продавцов."))
        return redirect("accounts_extras:account_home")

    product = get_object_or_404(Product, pk=pk)
    if product.seller_id != request.user.id:
        return HttpResponseForbidden("Not your product")

    if request.method == "POST":
        product.delete()
        messages.success(request, _("Товар удалён."))
        return redirect("accounts_extras:seller_products_list")

    return render(request, "accounts_extras/product_confirm_delete.html", {"product": product})
