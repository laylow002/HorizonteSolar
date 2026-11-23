import uuid
from datetime import timedelta
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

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

class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Subcategoria(models.Model):
    categoria = models.ForeignKey(Categoria, related_name='subcategorias', on_delete=models.CASCADE)
    nombre = models.CharField(max_length=100)

    class Meta:
        unique_together = ('categoria', 'nombre')
        ordering = ['categoria__nombre', 'nombre']

    def __str__(self):
        return f"{self.categoria.nombre} > {self.nombre}"

class Producto(models.Model):
    nombre = models.CharField(max_length=255, unique=True)
    descripcion = models.TextField()
    categoria = models.ForeignKey(Categoria, related_name='productos', on_delete=models.SET_NULL, null=True)
    subcategoria = models.ForeignKey(Subcategoria, related_name='productos', on_delete=models.SET_NULL, null=True, blank=True)
    cantidadMinima = models.PositiveIntegerField(default=1)
    pdfExplicativo = models.FileField(upload_to='productos/pdfs/', blank=True, null=True)

    def clean(self):
        super().clean()
        if self.subcategoria and self.categoria and self.subcategoria.categoria_id != self.categoria_id:
            raise ValidationError({"subcategoria": "La subcategoría no pertenece a la categoría seleccionada."})

    def precio_minimo(self):
        opcion = EstadoStock.objects.filter(articulo__producto=self, stock__gt=0).order_by('precio').first()
        return opcion.precio if opcion else None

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
    especificacion = models.CharField(max_length=100, help_text="Ej: 550W Monocristalino, 48V 100Ah, etc.")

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
        return f"[{self.estado}] {self.articulo} a ${self.precio}"

def caducidad_default():
    return timezone.now() + timedelta(hours=72)

class Pedido(models.Model):
    ESTADOS_PEDIDO = [
        ('PENDIENTE', 'Pendiente de confirmación'),
        ('CONFIRMADO', 'Confirmado'),
        ('CANCELADO', 'Cancelado'),
    ]

    usuario = models.ForeignKey(Usuario, related_name='pedidos', on_delete=models.CASCADE)
    fecha = models.DateTimeField(auto_now_add=True)
    fecha_caducidad = models.DateTimeField(default=caducidad_default)
    estado = models.CharField(max_length=20, choices=ESTADOS_PEDIDO, default='PENDIENTE')
    notas = models.TextField(blank=True, null=True)

    def calcular_total(self):
        return sum(item.subtotal() for item in self.items.all())

    @classmethod
    def cancelar_caducados(cls):
        with transaction.atomic():
            caducados = list(
                cls.objects.select_for_update().filter(
                    estado='PENDIENTE',
                    fecha_caducidad__lte=timezone.now(),
                )
            )
            for pedido in caducados:
                pedido.estado = 'CANCELADO'
                pedido.save()

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk:
                pedido_anterior = Pedido.objects.select_for_update().get(pk=self.pk)
                if pedido_anterior.estado != 'CANCELADO' and self.estado == 'CANCELADO':
                    for item in self.items.select_related('opcion_comprada').all():
                        if item.opcion_comprada_id:
                            opcion = EstadoStock.objects.select_for_update().get(pk=item.opcion_comprada_id)
                            opcion.stock += item.cantidad
                            opcion.save()
            super().save(*args, **kwargs)

    def __str__(self):
        return f"Pedido #{self.id} {self.usuario.username} ({self.estado})"

class Item(models.Model):
    pedido = models.ForeignKey(Pedido, related_name='items', on_delete=models.CASCADE)
    opcion_comprada = models.ForeignKey(EstadoStock, on_delete=models.SET_NULL, null=True)
    cantidad = models.PositiveIntegerField(default=1)
    precio = models.DecimalField(max_digits=10, decimal_places=2)

    def subtotal(self):
        return self.cantidad * self.precio

    def clean(self):
        super().clean()
        if self.pk is None and self.opcion_comprada:
            if self.opcion_comprada.stock < self.cantidad:
                raise ValidationError("No hay suficiente stock disponible para esta opción.")

    def save(self, *args, **kwargs):
        es_nuevo = self.pk is None
        with transaction.atomic():
            if es_nuevo and self.opcion_comprada_id:
                opcion = EstadoStock.objects.select_for_update().get(pk=self.opcion_comprada_id)
                if opcion.stock < self.cantidad:
                    raise ValidationError("No hay suficiente stock disponible para esta opción.")
                super().save(*args, **kwargs)
                opcion.stock -= self.cantidad
                opcion.save()
            else:
                super().save(*args, **kwargs)

    def __str__(self):
        if self.opcion_comprada:
            return f"{self.cantidad}x {self.opcion_comprada.articulo} [{self.opcion_comprada.estado}]"
        return f"{self.cantidad}x (Producto eliminado)"