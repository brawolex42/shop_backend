from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from decimal import Decimal
from catalog.models import Product
from .models import Cart, CartItem, Order, OrderItem

def _get_cart(user):
    cart, _ = Cart.objects.get_or_create(owner=user)
    return cart

@login_required
def add_to_cart(request, product_id: int):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = _get_cart(request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        item.qty += 1
        item.save(update_fields=['qty'])
    messages.success(request, 'Товар добавлен в корзину.')
    return redirect('orders:cart_view')

@login_required
def remove_from_cart(request, item_id: int):
    cart = _get_cart(request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()
    messages.info(request, 'Товар удалён из корзины.')
    return redirect('orders:cart_view')

@login_required
def cart_view(request):
    cart = _get_cart(request.user)
    items = cart.items.select_related('product')
    total = sum((i.product.price * i.qty for i in items), start=Decimal('0'))
    return render(request, 'orders/cart.html', {'cart': cart, 'items': items, 'total': total})

@login_required
def checkout(request):
    cart = _get_cart(request.user)
    items = list(cart.items.select_related('product'))
    if not items:
        messages.warning(request, 'Корзина пуста.')
        return redirect('catalog:product_list')

    order = Order.objects.create(buyer=request.user, status='new')
    for it in items:
        OrderItem.objects.create(
            order=order,
            product=it.product,
            price=it.product.price,  # фиксируем текущую цену
            qty=it.qty
        )
    # считаем суммы
    order.recalc_totals()
    order.status = 'paid'  # пока без интеграции платежей
    order.save()

    # очищаем корзину
    cart.items.all().delete()

    messages.success(request, 'Заказ оформлен!')
    return redirect('orders:order_success', order_id=order.id)

@login_required
def order_success(request, order_id: int):
    order = get_object_or_404(Order.objects.select_related('buyer'), pk=order_id, buyer=request.user)
    return render(request, 'orders/order_success.html', {'order': order})
