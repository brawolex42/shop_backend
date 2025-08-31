from django.db import models
from django.conf import settings
from decimal import Decimal, ROUND_HALF_UP
from django.utils.timezone import now as tz_now
from catalog.models import Product
from django.conf import settings as djsettings


# Корзина и её позиции
class Cart(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='carts')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart<{self.pk}> by {self.owner_id}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    qty = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ('cart', 'product')

    def __str__(self):
        return f"{self.product_id} x {self.qty} (cart {self.cart_id})"


# Заказ и его позиции
class Order(models.Model):
    STATUS_CHOICES = (
        ('new', 'new'),
        ('paid', 'paid'),
        ('shipped', 'shipped'),
        ('done', 'done'),
        ('canceled', 'canceled'),
    )

    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    created_at = models.DateTimeField(auto_now_add=True)

    # Суммы (в евро)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))              # сумма товаров (gross)
    admin_commission = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))   # комиссия площадки
    seller_earnings = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))    # доход продавца (без Stripe fee)

    # Платёж/интеграция
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    payment_intent_id = models.CharField(max_length=64, blank=True, default="")  # pi_...
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    # Для точного учёта из вебхука (не обязательно, но полезно)
    stripe_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))          # комиссия Stripe (факт)
    seller_payout = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))       # фактическая выплата продавцу (gross - platform - stripe)

    def __str__(self):
        return f"Order<{self.pk}> buyer={self.buyer_id} status={self.status}"

    @staticmethod
    def _quant(v: Decimal) -> Decimal:
        return v.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def recalc_totals(self, *, save: bool = False):
        """
        Пересчитывает total/admin_commission/seller_earnings по текущим позициям.
        Stripe fee здесь не учитываем — он приходит из вебхука и пишется отдельно.
        """
        total = Decimal('0')
        for item in self.items.all():
            total += (item.price * item.qty)

        total = self._quant(total)
        commission_percent = Decimal(str(getattr(djsettings, 'MARKETPLACE_COMMISSION_PERCENT', 5)))
        admin_commission = self._quant(total * commission_percent / Decimal('100'))
        seller_earnings = self._quant(total - admin_commission)

        self.total = total
        self.admin_commission = admin_commission
        self.seller_earnings = seller_earnings

        if save:
            self.save(update_fields=['total', 'admin_commission', 'seller_earnings'])

    def mark_paid(self, *, stripe_fee: Decimal | None = None, seller_payout: Decimal | None = None,
                  paid_at=None, status: str = 'paid', save: bool = True):
        """Пометить заказ оплаченным (вызывается из вебхука Stripe)."""
        self.is_paid = True
        self.status = status
        self.paid_at = paid_at or tz_now()
        if stripe_fee is not None:
            self.stripe_fee = self._quant(stripe_fee)
        # если передали фактическую выплату продавцу — сохраним
        if seller_payout is not None:
            self.seller_payout = self._quant(seller_payout)
        if save:
            self.save(update_fields=['is_paid', 'status', 'paid_at', 'stripe_fee', 'seller_payout'])

    # Утилита: предполагаем одного продавца в заказе (как в текущей логике).
    def get_seller(self):
        first = self.items.select_related('product__seller').first()
        return first.product.seller if first else None


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    price = models.DecimalField(max_digits=12, decimal_places=2)  # фиксируем цену на момент покупки
    qty = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"OrderItem<{self.pk}> order={self.order_id} product={self.product_id} x{self.qty}"
