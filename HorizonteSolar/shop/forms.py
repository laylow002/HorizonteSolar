from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UserChangeForm
from django.core.exceptions import ValidationError
from .limites import intento_fallido, login_bloqueado, login_correcto
from .models import *


class ContactoUnicoMixin:
    """Guarda el correo en minúsculas y no deja repetir un correo cambiando mayúsculas."""

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            return None
        existe = Usuario.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists()
        if existe:
            raise ValidationError("Ya existe una cuenta con este correo electrónico.")
        return email

    def clean_telefono(self):
        telefono = self.cleaned_data.get('telefono')
        return telefono.strip() if telefono and telefono.strip() else None


class UsuarioRegistroForm(ContactoUnicoMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ('username', 'email', 'telefono')


class UsuarioForm(ContactoUnicoMixin, UserChangeForm):
    password = None

    class Meta:
        model = Usuario
        fields = ('username', 'email', 'telefono', 'first_name', 'last_name')


class LoginForm(AuthenticationForm):
    error_messages = {
        'invalid_login': "Correo, teléfono o contraseña incorrectos.",
        'inactive': "Esta cuenta está desactivada.",
    }

    def clean(self):
        identificador = self.cleaned_data.get('username') or ''
        minutos = login_bloqueado(self.request, identificador)
        if minutos:
            raise ValidationError(
                f"Demasiados intentos fallidos. Vuelve a intentarlo dentro de {minutos} minuto(s).",
                code='bloqueado',
            )
        try:
            cleaned = super().clean()
        except ValidationError:
            intento_fallido(self.request, identificador)
            raise
        login_correcto(self.request, identificador)
        return cleaned


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = '__all__'
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 4}),
        }


class ArticuloEspecificoForm(forms.ModelForm):
    class Meta:
        model = ArticuloEspecifico
        fields = '__all__'


class UbicacionForm(forms.ModelForm):
    class Meta:
        model = Ubicacion
        fields = ('nombre', 'tipo')


class EstadoStockForm(forms.ModelForm):
    class Meta:
        model = EstadoStock
        fields = ('articulo', 'ubicacion', 'precio', 'stock', 'descripcion_pago')
        widgets = {
            'descripcion_pago': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['ubicacion'].required = True
        self.fields['ubicacion'].empty_label = "Selecciona una ubicación..."


class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ('estado', 'notas')
        widgets = {
            'notas': forms.Textarea(attrs={'rows': 3}),
        }