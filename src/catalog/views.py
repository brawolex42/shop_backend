from django.shortcuts import render, get_object_or_404
from .models import Product, Category

def product_list(request):
    qs = Product.objects.filter(is_active=True).select_related('category', 'seller').order_by('-created_at')
    q = request.GET.get('q')
    cat = request.GET.get('cat')
    if q:
        qs = qs.filter(title__icontains=q)
    if cat:
        qs = qs.filter(category__slug=cat)
    categories = Category.objects.order_by('name')
    return render(request, 'catalog/product_list.html', {
        'products': qs,
        'categories': categories,
        'current_query': q or '',
        'current_cat': cat or '',
    })

def product_detail(request, pk: int):
    product = get_object_or_404(Product.objects.select_related('category', 'seller'), pk=pk, is_active=True)
    images = product.images.all()
    return render(request, 'catalog/product_detail.html', {
        'product': product,
        'images': images,
    })
