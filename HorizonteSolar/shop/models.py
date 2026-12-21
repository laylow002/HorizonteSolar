import uuid
from datetime import timedelta
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone


class Usuario(AbstractUser):
    ROLES = [
        ('CLIENTE', 'Cliente'),
        ('CATALOGO', 'Gestor de Catálogo'),
        ('ADMIN', 'Administrador'),
    ]
    email = models.EmailField(unique=True, blank=True, null=True)
    telefono = models.CharField(max_length=20, unique=True, blank=True, null=True)
    rol = models.CharField(max_length=20, choices=ROLES, default='CLIENTE')

    @property
    def es_admin(self):
        return self.is_superuser or self.is_staff or self.rol == 'ADMIN'

    @property
    def puede_gestionar_catalogo(self):
        return self.es_admin or self.rol == 'CATALOGO'

    @property
    def puede_gestionar_pedidos(self):
        return self.es_admin

    @property
    def es_gestion(self):
        return self.es_admin or self.rol == 'CATALOGO'

    def clean(self):
        super().clean()
        if not self.email and not self.telefono:
            raise ValidationError("Debes proporcionar un correo electrónico o un número de teléfono.")

    def save(self, *args, **kwargs):
        if not self.username:
            self.username = f"User_{uuid.uuid4().hex[:8].upper()}"
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    nombre = models.CharField(max_length=255, unique=True)
    descripcion = models.TextField()
    categoria = models.ForeignKey(Categoria, related_name='productos', on_delete=models.SET_NULL, null=True)
    cantidadMinima = models.PositiveIntegerField(default=1)
    pdfExplicativo = models.FileField(upload_to='productos/pdfs/', blank=True, null=True)

    def precio_minimo(self):
        opcion = EstadoStock.objects.filter(articulo__producto=self, stock__gt=0).order_by('precio').first()
        return opcion.precio if opcion else None

    def imagen_portada(self):
        return self.imagenes.filter(es_portada=True).first() or self.imagenes.first()

    def __str__(self):
        return self.nombre


class ImagenProducto(models.Model):
    producto = models.ForeignKey(Producto, related_name='imagenes', on_delete=models.CASCADE)
    imagen = models.ImageField(upload_to='productos/carrusel/')
    orden = models.PositiveIntegerField(default=0)
    es_portada = models.BooleanField(default=False)

    class Meta:
        ordering = ['-es_portada', 'orden', 'id']

    def save(self, *args, **kwargs):
        if self.es_portada:
            ImagenProducto.objects.filter(producto=self.producto, es_portada=True).exclude(pk=self.pk).update(es_portada=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Imagen de {self.producto.nombre}"


class ArticuloEspecifico(models.Model):
    producto = models.ForeignKey(Producto, related_name='especificaciones', on_delete=models.CASCADE)
    especificacion = models.CharField(max_length=100, help_text="Ej: 550W Monocristalino, 48V 100Ah, etc.")

    class Meta:
        unique_together = ('producto', 'especificacion')

    def __str__(self):
        return f"{self.producto.nombre} - {self.especificacion}"


class Ubicacion(models.Model):
    TIPOS = [
        ('ALMACEN', 'En Almacén'),
        ('TRANSITO', 'En Tránsito'),
        ('RESERVA', 'Reservar'),
    ]
    nombre = models.CharField(max_length=100, unique=True)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='ALMACEN')

    class Meta:
        ordering = ['tipo', 'nombre']
        verbose_name = 'Ubicación'
        verbose_name_plural = 'Ubicaciones'

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"


class EstadoStock(models.Model):
    ESTADOS = [
        ('ALMACEN', 'En Almacén'),
        ('TRANSITO', 'En Tránsito'),
        ('RESERVA', 'Reservar'),
    ]
    articulo = models.ForeignKey(ArticuloEspecifico, related_name='estados', on_delete=models.CASCADE)
    ubicacion = models.ForeignKey(Ubicacion, related_name='stocks', on_delete=models.SET_NULL, null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='ALMACEN')
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    descripcion_pago = models.TextField(blank=True)

    @property
    def nombre_ubicacion(self):
        return self.ubicacion.nombre if self.ubicacion else self.get_estado_display()

    def save(self, *args, **kwargs):
        if self.ubicacion:
            self.estado = self.ubicacion.tipo
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.nombre_ubicacion}] {self.articulo} a ${self.precio}"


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
            return f"{self.cantidad}x {self.opcion_comprada.articulo} [{self.opcion_comprada.nombre_ubicacion}]"
        return f"{self.cantidad}x (Producto eliminado)"