from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from .models import *


class UsuarioRegistroForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ('username', 'email', 'telefono')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        return email.strip() if email and email.strip() else None

    def clean_telefono(self):
        telefono = self.cleaned_data.get('telefono')
        return telefono.strip() if telefono and telefono.strip() else None


class UsuarioForm(UserChangeForm):
    password = None

    class Meta:
        model = Usuario
        fields = ('username', 'email', 'telefono', 'first_name', 'last_name')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        return email.strip() if email and email.strip() else None

    def clean_telefono(self):
        telefono = self.cleaned_data.get('telefono')
        return telefono.strip() if telefono and telefono.strip() else None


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