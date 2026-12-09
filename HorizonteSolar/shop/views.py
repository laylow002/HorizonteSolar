import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import PasswordChangeView
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from .emails import enviar_correo_pedido
from .forms import *
from .models import *

logger = logging.getLogger(__name__)


def _bloquear_compra_admin(request):
    if request.user.is_authenticated and request.user.is_staff:
        messages.warning(request, "Las cuentas de administrador no pueden usar el carrito ni realizar compras.")
        return redirect("inicio")
    return None


class InicioView(ListView):
    template_name = "shop/inicio.html"
    model = Producto
    context_object_name = "productos"
    paginate_by = 12

    def get_queryset(self):
        Pedido.cancelar_caducados()
        queryset = Producto.objects.select_related("categoria").prefetch_related("imagenes").order_by("nombre")
        busqueda = self.request.GET.get("q")
        categoria_id = self.request.GET.get("categoria")
        if busqueda:
            queryset = queryset.filter(Q(nombre__icontains=busqueda) | Q(descripcion__icontains=busqueda))
        if categoria_id:
            queryset = queryset.filter(categoria_id=categoria_id)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categorias"] = Categoria.objects.all()
        return context


class UsuarioCreateView(CreateView):
    template_name = "shop/usuario_crear.html"
    model = Usuario
    form_class = UsuarioRegistroForm
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        messages.success(self.request, "Cuenta creada correctamente. Ya puedes iniciar sesión.")
        return super().form_valid(form)


class UsuarioDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    template_name = "shop/usuario_detalle.html"
    model = Usuario
    context_object_name = "usuario"

    def test_func(self):
        return self.request.user == self.get_object() or self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para ver este perfil.")
        return redirect("inicio")


class UsuarioUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    template_name = "shop/usuario_editar.html"
    model = Usuario
    form_class = UsuarioForm
    context_object_name = "usuario"

    def test_func(self):
        return self.request.user == self.get_object() or self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para editar este usuario.")
        return redirect("inicio")

    def get_success_url(self):
        messages.success(self.request, "Perfil actualizado correctamente.")
        return reverse_lazy("usuario_detalle", kwargs={"pk": self.object.pk})


class UsuarioPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    template_name = "shop/password_cambiar.html"

    def get_success_url(self):
        messages.success(self.request, "Contraseña actualizada correctamente.")
        return reverse_lazy("usuario_detalle", kwargs={"pk": self.request.user.pk})


class UsuarioDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Usuario
    success_url = reverse_lazy("inicio")

    def test_func(self):
        return self.request.user == self.get_object()

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para eliminar este usuario.")
        return redirect("inicio")

    def get(self, request, *args, **kwargs):
        return redirect("usuario_detalle", pk=self.get_object().pk)

    def get_success_url(self):
        messages.success(self.request, "Tu cuenta ha sido eliminada.")
        return super().get_success_url()


class ProductoCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Producto
    form_class = ProductoForm
    template_name = "shop/producto_crear.html"

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para crear productos.")
        return redirect("inicio")

    def form_valid(self, form):
        response = super().form_valid(form)
        for i, img in enumerate(self.request.FILES.getlist("imagenes")):
            ImagenProducto.objects.create(producto=self.object, imagen=img, orden=i)
        messages.success(self.request, "Producto creado correctamente en el catálogo.")
        return response

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.pk})


class ProductoDetailView(DetailView):
    model = Producto
    template_name = "shop/producto_detalle.html"
    context_object_name = "producto"

    def get_context_data(self, **kwargs):
        Pedido.cancelar_caducados()
        context = super().get_context_data(**kwargs)
        context["especificaciones"] = (
            self.object.especificaciones.filter(estados__isnull=False)
            .distinct()
            .prefetch_related("estados")
        )
        context["hay_stock_disponible"] = EstadoStock.objects.filter(
            articulo__producto=self.object,
            stock__gte=self.object.cantidadMinima,
        ).exists()
        return context


class ProductoUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Producto
    form_class = ProductoForm
    template_name = "shop/producto_editar.html"

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para editar productos.")
        return redirect("inicio")

    def form_valid(self, form):
        response = super().form_valid(form)
        orden_base = self.object.imagenes.count()
        for i, img in enumerate(self.request.FILES.getlist("imagenes")):
            ImagenProducto.objects.create(producto=self.object, imagen=img, orden=orden_base + i)
        messages.success(self.request, "Producto actualizado.")
        return response

    def get_success_url(self):
        return reverse_lazy("producto_detalle", kwargs={"pk": self.object.pk})


class ProductoDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Producto
    success_url = reverse_lazy("inicio")

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para eliminar productos.")
        return redirect("inicio")

    def get(self, request, *args, **kwargs):
        return redirect("producto_detalle", pk=self.get_object().pk)

    def get_success_url(self):
        messages.success(self.request, "Producto eliminado del catálogo.")
        return super().get_success_url()


class ArticuloEspecificoCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = ArticuloEspecifico
    form_class = ArticuloEspecificoForm
    template_name = "shop/especificacion_crear.html"

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para añadir especificaciones.")
        return redirect("inicio")

    def get_initial(self):
        initial = super().get_initial()
        producto_id = self.request.GET.get("producto")
        if producto_id and producto_id.isdigit():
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

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para añadir stock.")
        return redirect("inicio")

    def get_producto_param(self):
        producto_id = self.request.GET.get("producto")
        if producto_id and producto_id.isdigit():
            return Producto.objects.filter(pk=producto_id).first()
        return None

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["articulo"].queryset = ArticuloEspecifico.objects.select_related("producto").order_by(
            "producto__nombre", "especificacion"
        )
        form.fields["articulo"].empty_label = "Escribe para buscar un producto o especificación..."
        return form

    def get_initial(self):
        initial = super().get_initial()
        producto = self.get_producto_param()
        if producto:
            primer_articulo = producto.especificaciones.order_by("especificacion").first()
            if primer_articulo:
                initial["articulo"] = primer_articulo.pk
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        producto = self.get_producto_param()
        context["producto_origen"] = producto
        if producto and not producto.especificaciones.exists():
            context["producto_sin_especificacion"] = producto
        return context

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
        Pedido.cancelar_caducados()
        queryset = (
            Pedido.objects.select_related("usuario")
            .prefetch_related("items__opcion_comprada__articulo__producto")
            .order_by("-fecha")
        )

        if not self.request.user.is_staff:
            return queryset.filter(usuario=self.request.user)

        contacto = self.request.GET.get("contacto", "").strip()
        producto = self.request.GET.get("producto", "").strip()
        estado = self.request.GET.get("estado", "").strip()

        if contacto:
            queryset = queryset.filter(
                Q(usuario__telefono__icontains=contacto)
                | Q(usuario__email__icontains=contacto)
                | Q(usuario__username__icontains=contacto)
            )
        if producto:
            queryset = queryset.filter(
                Q(items__opcion_comprada__articulo__producto__nombre__icontains=producto)
                | Q(items__opcion_comprada__articulo__especificacion__icontains=producto)
            )
        if estado in ("PENDIENTE", "CONFIRMADO", "CANCELADO"):
            queryset = queryset.filter(estado=estado)

        return queryset.distinct()


class PedidoDetailView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    model = Pedido
    template_name = "shop/pedido_detalle.html"
    context_object_name = "pedido"

    def test_func(self):
        return self.request.user == self.get_object().usuario or self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para ver este pedido.")
        return redirect("mis_pedidos")

    def get_context_data(self, **kwargs):
        Pedido.cancelar_caducados()
        self.object.refresh_from_db()
        context = super().get_context_data(**kwargs)
        if self.request.user.is_staff:
            context["form_estado"] = PedidoForm(instance=self.object)
        return context


class PedidoUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Pedido
    form_class = PedidoForm

    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para modificar pedidos.")
        return redirect("mis_pedidos")

    def get(self, request, *args, **kwargs):
        return redirect("pedido_detalle", pk=self.get_object().pk)

    def form_valid(self, form):
        pedido_actual = Pedido.objects.get(pk=self.object.pk)
        if pedido_actual.estado == "CANCELADO":
            messages.error(self.request, "No se puede modificar un pedido cancelado.")
            return redirect("pedido_detalle", pk=self.object.pk)
        messages.success(self.request, "Pedido actualizado correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "No se pudo actualizar el pedido. Revisa los datos.")
        return redirect("pedido_detalle", pk=self.get_object().pk)

    def get_success_url(self):
        return reverse_lazy("pedido_detalle", kwargs={"pk": self.object.pk})


class PedidoDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Pedido

    def test_func(self):
        return self.request.user == self.get_object().usuario or self.request.user.is_staff

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return super().handle_no_permission()
        messages.error(self.request, "No tienes permiso para cancelar este pedido.")
        return redirect("mis_pedidos")

    def get(self, request, *args, **kwargs):
        return redirect("pedido_detalle", pk=self.get_object().pk)

    def form_valid(self, form):
        self.object = self.get_object()
        if self.object.estado == "CANCELADO":
            messages.warning(self.request, "Este pedido ya estaba cancelado.")
        elif self.object.estado == "CONFIRMADO" and not self.request.user.is_staff:
            messages.error(self.request, "No puedes cancelar un pedido que ya fue confirmado.")
            return redirect("pedido_detalle", pk=self.object.pk)
        else:
            self.object.estado = "CANCELADO"
            self.object.save()
            messages.success(self.request, "El pedido ha sido cancelado y el stock ha sido devuelto.")
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse_lazy("mis_pedidos")


def carrito_ver(request):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    Pedido.cancelar_caducados()
    carrito = request.session.get("carrito", {})
    items = []
    total = 0
    modificado = False

    for opcion_id, cantidad in list(carrito.items()):
        opcion = EstadoStock.objects.select_related("articulo__producto").filter(pk=opcion_id).first()
        if not opcion:
            del carrito[opcion_id]
            modificado = True
            continue
        minimo = opcion.articulo.producto.cantidadMinima
        subtotal = opcion.precio * cantidad
        total += subtotal
        sin_stock = cantidad > opcion.stock or opcion.stock < minimo
        items.append({
            "opcion": opcion,
            "cantidad": cantidad,
            "minimo": minimo,
            "subtotal": subtotal,
            "sin_stock": sin_stock,
        })

    if modificado:
        request.session["carrito"] = carrito
        request.session.modified = True

    hay_problemas_stock = any(item["sin_stock"] for item in items)
    return render(
        request,
        "shop/carrito.html",
        {"items": items, "total": total, "hay_problemas_stock": hay_problemas_stock},
    )


@require_POST
def carrito_agregar(request):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    Pedido.cancelar_caducados()
    opcion_id = request.POST.get("opcion_stock")
    if not opcion_id:
        messages.error(request, "Selecciona una opción disponible.")
        return redirect(request.META.get("HTTP_REFERER", "inicio"))

    try:
        cantidad = int(request.POST.get("cantidad", 1))
    except (TypeError, ValueError):
        messages.error(request, "Cantidad no válida.")
        return redirect(request.META.get("HTTP_REFERER", "inicio"))

    opcion = get_object_or_404(EstadoStock.objects.select_related("articulo__producto"), pk=opcion_id)
    producto = opcion.articulo.producto

    if cantidad < producto.cantidadMinima:
        messages.error(request, f"La cantidad mínima para este producto es {producto.cantidadMinima}.")
        return redirect("producto_detalle", pk=producto.pk)

    carrito = request.session.get("carrito", {})
    clave = str(opcion.pk)
    nueva_cantidad = carrito.get(clave, 0) + cantidad

    if nueva_cantidad > opcion.stock:
        messages.error(request, f"Solo quedan {opcion.stock} unidades disponibles de esta opción.")
        return redirect("producto_detalle", pk=producto.pk)

    carrito[clave] = nueva_cantidad
    request.session["carrito"] = carrito
    request.session.modified = True
    messages.success(request, f"{producto.nombre} añadido al carrito.")
    return redirect("producto_detalle", pk=producto.pk)


@require_POST
def carrito_actualizar(request, opcion_id):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    Pedido.cancelar_caducados()
    carrito = request.session.get("carrito", {})
    clave = str(opcion_id)
    if clave not in carrito:
        return redirect("carrito_ver")

    try:
        cantidad = int(request.POST.get("cantidad", 0))
    except (TypeError, ValueError):
        messages.error(request, "Cantidad no válida.")
        return redirect("carrito_ver")

    if cantidad <= 0:
        del carrito[clave]
        request.session["carrito"] = carrito
        request.session.modified = True
        messages.info(request, "Artículo eliminado del carrito.")
        return redirect("carrito_ver")

    opcion = get_object_or_404(EstadoStock.objects.select_related("articulo__producto"), pk=opcion_id)
    minimo = opcion.articulo.producto.cantidadMinima

    if cantidad < minimo:
        messages.error(request, f"La cantidad mínima es {minimo}.")
    elif cantidad > opcion.stock:
        messages.error(request, f"Solo hay {opcion.stock} unidades disponibles.")
    else:
        carrito[clave] = cantidad
        request.session["carrito"] = carrito
        request.session.modified = True
        messages.success(request, "Cantidad actualizada.")

    return redirect("carrito_ver")


@require_POST
def carrito_eliminar(request, opcion_id):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    carrito = request.session.get("carrito", {})
    clave = str(opcion_id)
    if clave in carrito:
        del carrito[clave]
        request.session["carrito"] = carrito
        request.session.modified = True
        messages.info(request, "Artículo eliminado del carrito.")
    return redirect("carrito_ver")


@require_POST
def carrito_vaciar(request):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    request.session["carrito"] = {}
    request.session.modified = True
    messages.info(request, "Carrito vaciado.")
    return redirect("carrito_ver")


@login_required
@require_POST
def pedido_confirmar(request):
    bloqueo = _bloquear_compra_admin(request)
    if bloqueo:
        return bloqueo

    Pedido.cancelar_caducados()
    carrito = request.session.get("carrito", {})
    if not carrito:
        messages.error(request, "Tu carrito está vacío.")
        return redirect("carrito_ver")

    notas = request.POST.get("notas", "").strip()

    with transaction.atomic():
        lineas = []
        for opcion_id, cantidad in carrito.items():
            opcion = EstadoStock.objects.select_for_update().select_related("articulo__producto").filter(pk=opcion_id).first()
            if not opcion:
                messages.error(request, "Uno de los artículos de tu carrito ya no existe.")
                return redirect("carrito_ver")
            minimo = opcion.articulo.producto.cantidadMinima
            if cantidad < minimo:
                messages.error(request, f"{opcion.articulo.producto.nombre} requiere una cantidad mínima de {minimo}.")
                return redirect("carrito_ver")
            if cantidad > opcion.stock:
                messages.error(request, f"Stock insuficiente para {opcion.articulo} (quedan {opcion.stock}).")
                return redirect("carrito_ver")
            lineas.append((opcion, cantidad))

        pedido = Pedido.objects.create(usuario=request.user, notas=notas)
        for opcion, cantidad in lineas:
            Item.objects.create(
                pedido=pedido,
                opcion_comprada=opcion,
                cantidad=cantidad,
                precio=opcion.precio,
            )

    request.session["carrito"] = {}
    request.session.modified = True

    try:
        enviar_correo_pedido(pedido)
    except Exception:
        logger.exception("Error enviando el correo del pedido #%s", pedido.id)

    messages.success(request, f"Pedido #{pedido.id} registrado. Tienes 72 horas para su confirmación.")
    return redirect("pedido_detalle", pk=pedido.pk)