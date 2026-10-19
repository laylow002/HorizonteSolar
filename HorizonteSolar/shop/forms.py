from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from .models import *

class UsuarioRegistroForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = ('username', 'email', 'telefono')

class UsuarioForm(UserChangeForm):
    password = None
    class Meta:
        model = Usuario
        fields = ('username', 'email', 'telefono', 'first_name', 'last_name')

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

class EstadoStockForm(forms.ModelForm):
    class Meta:
        model = EstadoStock
        fields = '__all__'
        widgets = {
            'descripcion_pago': forms.Textarea(attrs={'rows': 3}),
        }

class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ('estado', 'notas')
        widgets = {
            'notas': forms.Textarea(attrs={'rows': 3}),
        }