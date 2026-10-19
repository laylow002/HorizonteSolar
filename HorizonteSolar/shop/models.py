from django.db import models

# Create your models here.

import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError

# 1. USUARIOS Y AUTENTICACIÓN
class Usuario(AbstractUser):
    email = models.EmailField(unique=True, blank=True, null=True)
    telefono = models.CharField(max_length=20, unique=True, blank=True, null=True)

    def clean(self):
        super().clean()
        if not self.email and not self.telefono:
            raise ValidationError("Debes proporcionar un correo electrónico o un número de teléfono.")

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = f"User_{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username

# 2. CATÁLOGO: PRODUCTOS Y ESPECIFICACIONES
class Producto(models.Model):
    nombre = models.CharField(max_length=255, unique=True)
    descripcion = models.TextField()
    cantidadMinima = models.PositiveIntegerField(default=1)
    pdfExplicativo = models.FileField(upload_to='productos/pdfs/', blank=True, null=True)
    
    def __str__(self):
        return self.nombre

class ImagenProducto(models.Model):
    producto = models.ForeignKey(Producto, related_name='imagenes', on_delete=models.CASCADE)
    imagen = models.ImageField(upload_to='productos/carrusel/')
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['orden']

    def __str__(self):
        return f"Imagen de {self.producto.nombre}"

class ArticuloEspecifico(models.Model):
    producto = models.ForeignKey(Producto, related_name='especificaciones', on_delete=models.CASCADE)
    especificacion = models.CharField(max_length=100, help_text="8GB RAM, 256GB SSD, etc.")
    
    class Meta:
        unique_together = ('producto', 'especificacion')

    def __str__(self):
        return f"{self.producto.nombre} - {self.especificacion}"

class EstadoStock(models.Model):
    ESTADOS = [
        ('ALMACEN', 'En Almacén'),
        ('TRANSITO', 'En Tránsito'),
        ('RESERVA', 'Reservar'),
    ]
    articulo = models.ForeignKey(ArticuloEspecifico, related_name='estados', on_delete=models.CASCADE)
    estado = models.CharField(max_length=20, choices=ESTADOS)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    descripcion_pago = models.TextField(blank=True)

    def __str__(self):
        return f"[{self.estado}] {self.articulo} a {self.precio}€"

# 3. REGISTRO DE COMPRAS (FACTURAS/PEDIDOS)
class Pedido(models.Model):
    ESTADOS_PEDIDO = [
        ('PENDIENTE', 'Pendiente de confirmación'),
        ('CONFIRMADO', 'Confirmado'),
        ('CANCELADO', 'Cancelado'),
    ]
    
    usuario = models.ForeignKey(Usuario, related_name='pedidos', on_delete=models.CASCADE)
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=20, choices=ESTADOS_PEDIDO, default='PENDIENTE')
    notas = models.TextField(blank=True, null=True)

    def calcular_total(self):
        return sum(item.subtotal() for item in self.items.all())

    def __str__(self):
        return f"Pedido #{self.id} - {self.usuario.username} ({self.estado})"

class Item(models.Model):
    pedido = models.ForeignKey(Pedido, related_name='items', on_delete=models.CASCADE)
    opcion_comprada = models.ForeignKey(EstadoStock, on_delete=models.SET_NULL, null=True)
    cantidad = models.PositiveIntegerField(default=1)
    precio = models.DecimalField(max_digits=10, decimal_places=2)

    def subtotal(self):
        return self.cantidad * self.precio

    def __str__(self):
        if self.opcion_comprada:
            return f"{self.cantidad}x {self.opcion_comprada.articulo} [{self.opcion_comprada.estado}]"
        return f"{self.cantidad}x (Producto eliminado)"