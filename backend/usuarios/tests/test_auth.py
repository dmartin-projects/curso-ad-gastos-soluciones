import re

import pytest
from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from usuarios.models import Usuario

pytestmark = pytest.mark.django_db
A = "/api/v1/auth/"


@pytest.fixture(autouse=True)
def limpiar_cache():
    cache.clear()


def test_registro_verificacion_login_refresh_logout(django_capture_on_commit_callbacks):
    c = APIClient()
    with django_capture_on_commit_callbacks(execute=True):
        r = c.post(A + "registro/", {"email": "Ana@Example.com", "nombre": "Ana", "password": "una-clave-muy-larga-77"})
    assert r.status_code == 201, r.json()
    assert c.post(A + "login/", {"email": "ana@example.com", "password": "una-clave-muy-larga-77"}).status_code == 401
    uid, token = re.search(r"uid=(\S+)&token=(\S+)", mail.outbox[0].body).groups()
    assert c.post(A + "verificar-email/", {"uid": uid, "token": token}).status_code == 204
    r = c.post(A + "login/", {"email": "ana@example.com", "password": "una-clave-muy-larga-77"})
    assert r.status_code == 200 and "access" in r.json() and r.cookies["refresh"]["httponly"]
    c2 = APIClient()
    c2.credentials(HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
    assert c2.get(A + "me/").json()["email"] == "ana@example.com"
    assert c.post(A + "refresh/").status_code == 200
    assert c.post(A + "logout/").status_code == 204
    assert c.post(A + "refresh/").status_code == 401


def test_cambiar_password_cierra_las_demas_sesiones_y_esta_sigue():
    from conftest import UsuarioFactory

    u = UsuarioFactory()
    otra = APIClient()  # el móvil, con su propia sesión
    assert otra.post(A + "login/", {"email": u.email, "password": "clave-segura-123"}).status_code == 200
    esta = APIClient()
    viejo = esta.post(A + "login/", {"email": u.email, "password": "clave-segura-123"}).json()["access"]
    esta.credentials(HTTP_AUTHORIZATION="Bearer " + viejo)
    r = esta.post(A + "cambiar-password/", {"actual": "clave-segura-123", "nueva": "otra-clave-larga-99"})
    assert r.status_code == 200
    assert esta.get(A + "me/").status_code == 401  # el access de antes ya no vale (CHECK_REVOKE_TOKEN)…
    esta.credentials(HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
    assert esta.get(A + "me/").status_code == 200  # …pero esta pestaña sigue dentro, con el nuevo
    assert esta.post(A + "refresh/").status_code == 200  # y con su cookie nueva
    assert otra.post(A + "refresh/").status_code == 401  # el móvil vuelve a entrar


def test_el_email_no_distingue_mayusculas():
    from conftest import UsuarioFactory

    UsuarioFactory(email="ana@example.com")
    r = APIClient().post(A + "login/", {"email": "ANA@Example.com", "password": "clave-segura-123"})
    assert r.status_code == 200 and "access" in r.json()  # get_by_natural_key del manager
    with pytest.raises(IntegrityError), transaction.atomic():  # y la BD no admite otra "Ana@…"
        Usuario.objects.create_user("Ana@Example.com", "otra-clave-larga-99")


def test_enlaces_y_contrasenas_con_el_formato_de_error(api):
    from conftest import UsuarioFactory
    from usuarios.services import generar_enlace

    falso = {"uid": "MQ", "token": "falso"}
    for ruta in ("verificar-email/", "recuperar-password/confirmar/"):
        r = api.post(A + ruta, falso | {"password": "una-clave-muy-larga-77"})
        assert r.status_code == 400 and r.json()["type"] == "enlace_no_valido"
        assert r.json()["title"] == "Enlace no válido o caducado."
    enlace = generar_enlace(UsuarioFactory(), "nueva-password")
    uid, token = re.search(r"uid=(\S+)&token=(\S+)", enlace).groups()
    r = api.post(A + "recuperar-password/confirmar/", {"uid": uid, "token": token, "password": "123"})
    assert r.status_code == 400 and set(r.json()["errors"]) == {"password"}  # todos los motivos, en su campo


def test_refresh_con_una_cookie_forjada_sin_jti_es_401():
    import time

    import jwt

    # sin jti y firmado con otra clave: no hay nada que bloquear, y el serializer lo rechaza
    falso = jwt.encode({"token_type": "refresh", "exp": int(time.time()) + 60}, "una-clave-que-no-es-la-del-servidor")
    c = APIClient()
    c.cookies["refresh"] = falso
    assert c.post(A + "refresh/").status_code == 401


# transaction=True: cada hilo usa su propia conexión y solo ve lo confirmado (como dos requests reales)
@pytest.mark.django_db(transaction=True)
def test_dos_refresh_a_la_vez_con_la_misma_cookie_solo_uno_rota(monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connection
    from rest_framework_simplejwt.tokens import RefreshToken

    from conftest import UsuarioFactory

    u = UsuarioFactory()
    c = APIClient()
    assert c.post(A + "login/", {"email": u.email, "password": "clave-segura-123"}).status_code == 200
    cookie = c.cookies["refresh"].value

    # Ensancha la carrera: cada request espera (hasta 1 s) a que la otra también haya comprobado que la
    # cookie no está en la lista negra. Sin el bloqueo, las dos pasan y las dos rotan
    original, barrera = RefreshToken.check_blacklist, threading.Barrier(2, timeout=1)

    def comprobar_y_esperar(token):
        original(token)
        try:
            barrera.wait()
        except threading.BrokenBarrierError:
            pass  # la otra request está esperando el bloqueo: no llegará

    monkeypatch.setattr(RefreshToken, "check_blacklist", comprobar_y_esperar)

    def refrescar(_):
        cliente = APIClient()
        cliente.cookies["refresh"] = cookie
        try:
            return cliente.post(A + "refresh/").status_code
        finally:
            connection.close()  # la conexión de este hilo

    with ThreadPoolExecutor(max_workers=2) as hilos:
        assert sorted(hilos.map(refrescar, range(2))) == [200, 401]


def test_refresh_con_un_jti_que_la_bd_no_acepta_es_401():
    import time

    import jwt

    # un byte nulo en el jti: se rechaza al verificar la firma, antes de llegar a PostgreSQL (500)
    falso = jwt.encode(
        {"token_type": "refresh", "exp": int(time.time()) + 60, "jti": "a\x00b"}, "una-clave-ajena-de-32-bytes!!"
    )
    c = APIClient()
    c.cookies["refresh"] = falso
    assert c.post(A + "refresh/").status_code == 401
