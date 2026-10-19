from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.db.models import Q

Usuario = get_user_model()

class CorreoTelefonoBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        try:
            usuario = Usuario.objects.get(Q(email=username) | Q(telefono=username))
        except Usuario.DoesNotExist:
            return None

        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None