from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

Usuario = get_user_model()

class CorreoTelefonoBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        identificador = username.strip()
        if not identificador:
            return None
        candidatos = list(
            Usuario.objects.filter(Q(email__iexact=identificador) | Q(telefono=identificador))[:5]
        )
        if not candidatos:
            # Mismo coste que comprobar una contraseña, para no delatar qué cuentas existen.
            Usuario().set_password(password)
            return None

        # Si hubiera correos repetidos en mayúsculas/minúsculas de antes del arreglo,
        # cada dueño sigue pudiendo entrar con su propia contraseña.
        for usuario in candidatos:
            if usuario.check_password(password) and self.user_can_authenticate(usuario):
                return usuario
        return None