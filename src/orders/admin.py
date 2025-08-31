from django.contrib import admin
from .models import Cart, CartItem, Order, OrderItem

def recalc_order_totals(modeladmin, request, queryset):
    for o in queryset:
        o.recalc_totals()
        o.save()
recalc_order_totals.short_description = "Пересчитать суммы выбранных заказов"

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'price', 'qty')

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'buyer', 'total', 'admin_commission', 'seller_earnings', 'status', 'created_at')
    list_filter = ('status',)
    inlines = [OrderItemInline]
    actions = [recalc_order_totals]

admin.site.register(Cart)
admin.site.register(CartItem)
