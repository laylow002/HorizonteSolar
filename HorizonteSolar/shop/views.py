from django.utils import timezone
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.contrib.auth.decorators import login_required

from .models import *
from .forms import *

class InicioView(ListView):
    template_name = "shop/inicio.html" 
    model = Producto
    context_object_name = "productos"
    paginate_by = 12

    def get_queryset(self):
        queryset = Producto.objects.all().order_by("nombre")
        busqueda = self.request.GET.get("q")
        if busqueda:
            queryset = queryset.filter(Q(nombre__icontains=busqueda) | Q(descripcion__icontains=busqueda))
        return queryset

class UsuarioCreateView(CreateView):
    template_name = "shop/usuario_crear.html"
    model = Usuario
    form_class = UsuarioRegistroForm
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        messages.success(self.request, "Cuenta creada correctamente. Ya puedes iniciar sesión.")
        return super().form_valid(form)

class UsuarioDetailView(LoginRequiredMixin, DetailView):
    template_name = "shop/usuario_detalle.html"
    model = Usuario
    context_object_name = "usuario"

class UsuarioUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    template_name = "shop/usuario_editar.html"
    model = Usuario
    form_class = UsuarioForm
    context_object_name = "usuario"

    def test_func(self):
        return self.request.user == self.get_object() or self.request.user.is_staff

    def handle_no_permission(self):
        messages.error(self.request, "No tienes permiso para editar este usuario.")
        return redirect("inicio")

    def get_success_url(self):
        messages.success(self.request, "Perfil actualizado correctamente.")
        return reverse_lazy("usuario_detalle", kwargs={"pk": self.object.pk})

class UsuarioDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Usuario
    success_url = reverse_lazy("inicio")

    def test_func(self):
        return self.request.user == self.get_object()

    def handle_no_permission(self):
        messages.error(self.request, "No tienes permiso para eliminar este usuario.")
        return redirect("inicio")

    def get_success_url(self):
        messages.success(self.request, "Tu cuenta ha sido eliminada.")
        return super().get_success_url()

class ProductoCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Producto
    form_class = ProductoForm
    template_name = "shop/producto_crear.html"

    def test_func(self):
        return self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "Producto creado correctamente en el catálogo.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.pk})

class ProductoDetailView(DetailView):
    model = Producto
    template_name = "shop/producto_detalle.html"
    context_object_name = "producto"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['especificaciones'] = self.object.especificaciones.all()
        return context

class ProductoUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Producto
    form_class = ProductoForm
    template_name = "shop/producto_editar.html"

    def test_func(self):
        return self.request.user.is_staff

    def get_success_url(self):
        messages.success(self.request, "Producto actualizado.")
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.pk})

class ProductoDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Producto
    success_url = reverse_lazy("inicio")

    def test_func(self):
        return self.request.user.is_staff

    def get_success_url(self):
        messages.success(self.request, "Producto eliminado del catálogo.")
        return super().get_success_url()

class ArticuloEspecificoCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = ArticuloEspecifico
    form_class = ArticuloEspecificoForm
    template_name = "shop/especificacion_crear.html"

    def test_func(self):
        return self.request.user.is_staff

    def get_initial(self):
        initial = super().get_initial()
        producto_id = self.request.GET.get("producto")
        if producto_id:
            producto = get_object_or_404(Producto, pk=producto_id)
            initial["producto"] = producto
        return initial

    def form_valid(self, form):
        messages.success(self.request, "Variante/Especificación añadida correctamente.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.producto.pk})

class EstadoStockCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = EstadoStock
    form_class = EstadoStockForm
    template_name = "shop/stock_crear.html"

    def test_func(self):
        return self.request.user.is_staff

    def form_valid(self, form):
        messages.success(self.request, "Lote de stock añadido correctamente.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.articulo.producto.pk})

class PedidoListView(LoginRequiredMixin, ListView):
    model = Pedido
    template_name = "shop/mis_pedidos.html"
    context_object_name = "pedidos"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Pedido.objects.all().order_by("-fecha")
        return Pedido.objects.filter(usuario=self.request.user).order_by("-fecha")

class PedidoDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Pedido
    template_name = "shop/pedido_detalle.html"
    context_object_name = "pedido"

    def test_func(self):
        return self.request.user == self.get_object().usuario or self.request.user.is_staff

class PedidoDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Pedido
    template_name = "shop/pedido_cancelar.html"

    def test_func(self):
        return self.request.user == self.get_object().usuario or self.request.user.is_staff

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.estado = 'CANCELADO'
        self.object.save()
        messages.success(request, "El pedido ha sido cancelado y el stock ha sido devuelto.")
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse_lazy("mis_pedidos")