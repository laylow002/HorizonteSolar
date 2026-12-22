import shutil
import tempfile

from django.core.cache import caches
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import UsuarioForm, UsuarioRegistroForm
from .models import Usuario

CACHE_TEST = tempfile.mkdtemp(prefix='hs_login_cache_')


@override_settings(CACHES={
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'login': {'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache', 'LOCATION': CACHE_TEST},
})
class LoginTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(CACHE_TEST, ignore_errors=True)

    def setUp(self):
        caches['login'].clear()
        self.usuario = Usuario.objects.create_user(
            username='cliente', email='cliente@ejemplo.com', password='ClaveSegura.2026'
        )

    def login(self, identificador, password, ip='1.2.3.4'):
        return self.client.post(
            reverse('login'),
            {'username': identificador, 'password': password},
            HTTP_X_REAL_IP=ip,
        )

    def test_login_correcto_con_email_en_mayusculas(self):
        r = self.login('CLIENTE@Ejemplo.com', 'ClaveSegura.2026')
        self.assertEqual(r.status_code, 302)

    def test_bloquea_tras_5_fallos_aunque_luego_acierte(self):
        for _ in range(5):
            r = self.login('cliente@ejemplo.com', 'mala')
            self.assertContains(r, 'incorrectos')
        r = self.login('cliente@ejemplo.com', 'ClaveSegura.2026')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Demasiados intentos')

    def test_bloqueo_de_cuenta_vale_desde_otra_ip(self):
        for _ in range(5):
            self.login('cliente@ejemplo.com', 'mala', ip='9.9.9.9')
        r = self.login('cliente@ejemplo.com', 'ClaveSegura.2026', ip='8.8.8.8')
        self.assertContains(r, 'Demasiados intentos')

    def test_bloquea_ip_que_prueba_muchas_cuentas(self):
        for i in range(20):
            self.login(f'otro{i}@ejemplo.com', 'mala', ip='5.5.5.5')
        r = self.login('cliente@ejemplo.com', 'ClaveSegura.2026', ip='5.5.5.5')
        self.assertContains(r, 'Demasiados intentos')
        r = self.login('cliente@ejemplo.com', 'ClaveSegura.2026', ip='6.6.6.6')
        self.assertEqual(r.status_code, 302)

    def test_login_correcto_reinicia_fallos_de_la_cuenta(self):
        for _ in range(4):
            self.login('cliente@ejemplo.com', 'mala')
        self.assertEqual(self.login('cliente@ejemplo.com', 'ClaveSegura.2026').status_code, 302)
        self.client.logout()
        for _ in range(4):
            self.login('cliente@ejemplo.com', 'mala')
        self.assertEqual(self.login('cliente@ejemplo.com', 'ClaveSegura.2026').status_code, 302)

    def test_duplicado_antiguo_no_bloquea_al_dueno(self):
        # Simula un duplicado creado antes del arreglo (saltándose save()).
        otro = Usuario.objects.create_user(username='intruso', password='OtraClave.2026')
        Usuario.objects.filter(pk=otro.pk).update(email='CLIENTE@ejemplo.com')
        self.assertEqual(self.login('cliente@ejemplo.com', 'ClaveSegura.2026').status_code, 302)


class EmailUnicoTests(TestCase):
    def setUp(self):
        Usuario.objects.create_user(username='cliente', email='cliente@ejemplo.com', password='x')

    def test_registro_rechaza_email_con_otras_mayusculas(self):
        form = UsuarioRegistroForm(data={
            'username': 'nuevo', 'email': 'Cliente@EJEMPLO.com', 'telefono': '',
            'password1': 'ClaveSegura.2026', 'password2': 'ClaveSegura.2026',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_registro_guarda_email_en_minusculas(self):
        form = UsuarioRegistroForm(data={
            'username': 'nuevo', 'email': ' Nuevo@Ejemplo.COM ', 'telefono': '',
            'password1': 'ClaveSegura.2026', 'password2': 'ClaveSegura.2026',
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().email, 'nuevo@ejemplo.com')

    def test_editar_perfil_mantiene_su_propio_email(self):
        usuario = Usuario.objects.get(username='cliente')
        form = UsuarioForm(instance=usuario, data={
            'username': 'cliente', 'email': 'CLIENTE@ejemplo.com', 'telefono': '',
            'first_name': '', 'last_name': '',
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_editar_perfil_no_puede_quitar_email_ajeno(self):
        otro = Usuario.objects.create_user(username='otro', email='otro@ejemplo.com', password='x')
        form = UsuarioForm(instance=otro, data={
            'username': 'otro', 'email': 'Cliente@Ejemplo.com', 'telefono': '',
            'first_name': '', 'last_name': '',
        })
        self.assertFalse(form.is_valid())


class PaginacionCatalogoTests(TestCase):
    # 15 productos por página: 250 productos son 17 páginas.
    @classmethod
    def setUpTestData(cls):
        from .models import Categoria, Producto
        cat = Categoria.objects.create(nombre='Paneles')
        Producto.objects.bulk_create(
            Producto(nombre=f'Panel {i:03d}', descripcion='x', categoria=cat) for i in range(250)
        )
        cls.cat = cat

    def get(self, **params):
        return self.client.get(reverse('inicio'), params)

    def test_primer_bloque_muestra_1_al_10_y_siguiente_va_a_11(self):
        r = self.get()
        self.assertEqual(list(r.context['paginas_bloque']), list(range(1, 11)))
        self.assertIsNone(r.context['bloque_anterior'])
        self.assertEqual(r.context['bloque_siguiente'], 11)
        self.assertContains(r, 'Siguiente')

    def test_segundo_bloque_va_del_11_al_17(self):
        r = self.get(page=13)
        self.assertEqual(list(r.context['paginas_bloque']), list(range(11, 18)))
        self.assertEqual(r.context['bloque_anterior'], 10)
        self.assertIsNone(r.context['bloque_siguiente'])

    def test_pagina_fuera_de_rango_lleva_a_la_ultima(self):
        r = self.get(page=999)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['page_obj'].number, 17)
        r = self.get(page='abc')
        self.assertEqual(r.context['page_obj'].number, 1)

    def test_enlaces_mantienen_la_busqueda_escapada(self):
        r = self.get(q='Panel & "x"', categoria=self.cat.pk)
        self.assertNotIn('page', r.context['filtros_query'])
        self.assertIn('q=Panel+%26+%22x%22', r.context['filtros_query'])
