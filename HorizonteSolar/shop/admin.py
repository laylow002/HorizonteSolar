from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import *

@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ('username', 'email', 'telefono', 'is_staff', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Contacto adicional', {'fields': ('telefono',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Contacto adicional', {'fields': ('email', 'telefono')}),
    )

admin.site.register(Categoria)
admin.site.register(Subcategoria)

class ImagenProductoInline(admin.TabularInline):
    model = ImagenProducto
    extra = 1

class ArticuloEspecificoInline(admin.TabularInline):
    model = ArticuloEspecifico
    extra = 1

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria', 'subcategoria', 'cantidadMinima')
    list_filter = ('categoria', 'subcategoria')
    search_fields = ('nombre',)
    inlines = [ImagenProductoInline, ArticuloEspecificoInline]

class EstadoStockInline(admin.TabularInline):
    model = EstadoStock
    extra = 1

@admin.register(ArticuloEspecifico)
class ArticuloEspecificoAdmin(admin.ModelAdmin):
    list_display = ('producto', 'especificacion')
    list_filter = ('producto',)
    inlines = [EstadoStockInline]

class ItemInline(admin.TabularInline):
    model = Item
    extra = 0
    readonly_fields = ('opcion_comprada', 'cantidad', 'precio')

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'estado', 'fecha', 'calcular_total')
    list_filter = ('estado', 'fecha')
    inlines = [ItemInline]