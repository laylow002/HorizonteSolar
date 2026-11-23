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
        try:
            usuario = Usuario.objects.get(Q(email__iexact=identificador) | Q(telefono=identificador))
        except (Usuario.DoesNotExist, Usuario.MultipleObjectsReturned):
            return None

        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None