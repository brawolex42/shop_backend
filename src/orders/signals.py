# src/orders/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import OrderItem

@receiver([post_save, post_delete], sender=OrderItem)
def recalc_order_totals(sender, instance: OrderItem, **kwargs):
    order = instance.order
    order.recalc_totals(save=True)
