"""Límite de intentos fallidos de inicio de sesión.

Cuenta los fallos por cuenta (lo que se escribe en "Correo o Teléfono") y por IP
dentro de una ventana de tiempo. Al llegar al límite, el login queda bloqueado
hasta que termine la ventana.
"""
import hashlib
import time

from django.conf import settings
from django.core.cache import caches

VENTANA_SEGUNDOS = getattr(settings, 'LOGIN_VENTANA_SEGUNDOS', 15 * 60)
MAX_FALLOS_CUENTA = getattr(settings, 'LOGIN_MAX_FALLOS_CUENTA', 5)
MAX_FALLOS_IP = getattr(settings, 'LOGIN_MAX_FALLOS_IP', 20)


def _cache():
    return caches['login']


def _ip(request):
    if request is None:
        return 'desconocida'
    # PythonAnywhere pone la IP real del cliente en X-Real-IP.
    return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR') or 'desconocida'


def _clave(tipo, valor):
    resumen = hashlib.sha256(str(valor).strip().lower().encode('utf-8')).hexdigest()
    return f'login:{tipo}:{resumen}'


def _claves(request, identificador):
    return [
        (_clave('cuenta', identificador), MAX_FALLOS_CUENTA),
        (_clave('ip', _ip(request)), MAX_FALLOS_IP),
    ]


def login_bloqueado(request, identificador):
    """Devuelve los minutos que faltan si está bloqueado, o 0 si puede intentarlo."""
    ahora = time.time()
    restante = 0
    for clave, limite in _claves(request, identificador):
        datos = _cache().get(clave)
        if datos and datos[0] >= limite:
            restante = max(restante, VENTANA_SEGUNDOS - (ahora - datos[1]))
    if restante <= 0:
        return 0
    return int(restante // 60) + 1


def intento_fallido(request, identificador):
    ahora = time.time()
    for clave, _limite in _claves(request, identificador):
        datos = _cache().get(clave)
        if not datos or ahora - datos[1] >= VENTANA_SEGUNDOS:
            datos = [0, ahora]
        datos[0] += 1
        caduca = max(1, int(VENTANA_SEGUNDOS - (ahora - datos[1])))
        _cache().set(clave, datos, caduca)


def login_correcto(request, identificador):
    # Un login correcto limpia los fallos de esa cuenta, no los de la IP.
    _cache().delete(_clave('cuenta', identificador))
