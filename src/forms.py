# src/accounts_extras/forms.py
from django import forms
from django.contrib.auth import get_user_model

User = get_user_model()

class _BaseRegisterForm(forms.Form):
    email = forms.EmailField(label="Email")
    first_name = forms.CharField(label="Имя", required=False, max_length=150)
    last_name = forms.CharField(label="Фамилия", required=False, max_length=150)
    password1 = forms.CharField(label="Пароль", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Пароль ещё раз", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже существует.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Пароли не совпадают.")
        return cleaned

class SellerRegisterForm(_BaseRegisterForm):
    shop_name = forms.CharField(label="Название магазина", required=False, max_length=150)

class BuyerRegisterForm(_BaseRegisterForm):
    phone = forms.CharField(label="Телефон", required=False, max_length=32)
