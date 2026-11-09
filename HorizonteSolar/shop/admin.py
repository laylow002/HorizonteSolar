from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import *

admin.site.register(Usuario, UserAdmin)
admin.site.register(Categoria)
admin.site.register(Subcategoria)

class ArticuloEspecificoInline(admin.TabularInline):
    model = ArticuloEspecifico
    extra = 1

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'cantidadMinima')
    search_fields = ('nombre',)
    inlines = [ArticuloEspecificoInline]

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