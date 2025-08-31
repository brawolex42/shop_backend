from django import forms
from django.forms import inlineformset_factory
from .models import Product, ProductImage

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["title", "price", "category", "description", "is_active"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "input"}),
            "price": forms.NumberInput(attrs={"step": "0.01", "class": "input"}),
            "category": forms.Select(attrs={"class": "input"}),
            "description": forms.Textarea(attrs={"rows": 4, "class": "input"}),
            "is_active": forms.CheckboxInput(attrs={"class": "input"}),
        }

class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["image"]
        widgets = {
            "image": forms.ClearableFileInput(attrs={"class": "input"})
        }

ProductImageFormSet = inlineformset_factory(
    parent_model=Product,
    model=ProductImage,
    form=ProductImageForm,
    fields=["image"],
    extra=3,
    can_delete=True,
)
