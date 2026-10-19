from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.InicioView.as_view(), name='inicio'),
    path('login/', auth_views.LoginView.as_view(template_name='shop/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='inicio'), name='logout'),
    path('usuario/nuevo/', views.UsuarioCreateView.as_view(), name='usuario_crear'),
    path('usuario/<int:pk>/', views.UsuarioDetailView.as_view(), name='usuario_detalle'),
    path('usuario/<int:pk>/editar/', views.UsuarioUpdateView.as_view(), name='usuario_editar'),
    path('usuario/<int:pk>/borrar/', views.UsuarioDeleteView.as_view(), name='usuario_borrar'),
    path('producto/nuevo/', views.ProductoCreateView.as_view(), name='producto_crear'),
    path('producto/<int:pk>/detalle/', views.ProductoDetailView.as_view(), name='producto_detalle'),
    path('producto/<int:pk>/editar/', views.ProductoUpdateView.as_view(), name='producto_editar'),
    path('producto/<int:pk>/eliminar/', views.ProductoDeleteView.as_view(), name='producto_eliminar'),
    path('especificacion/nueva/', views.ArticuloEspecificoCreateView.as_view(), name='especificacion_crear'),
    path('stock/nuevo/', views.EstadoStockCreateView.as_view(), name='stock_crear'),
    path('mis-pedidos/', views.PedidoListView.as_view(), name='mis_pedidos'),
    path('pedido/<int:pk>/detalle/', views.PedidoDetailView.as_view(), name='pedido_detalle'),
    path('pedido/<int:pk>/cancelar/', views.PedidoDeleteView.as_view(), name='pedido_cancelar'),
]