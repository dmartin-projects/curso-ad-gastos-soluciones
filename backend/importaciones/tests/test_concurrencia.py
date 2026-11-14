"""Módulo 75: deshacer frente a un lote en vuelo, con PostgreSQL de verdad y dos hilos (cada uno, su conexión)."""

import threading
import time

import pytest
from django.db import connection

from finanzas.models import Movimiento
from importaciones import services
from importaciones.models import Importacion

E = Importacion.Estado


@pytest.mark.django_db(transaction=True)
def test_deshacer_espera_al_lote_que_esta_creando_movimientos(escenario, subir, mocker):
    """Otro lote ha fallado (la importación está en error) mientras este sigue creando: deshacer tiene que esperar a
    que termine y borrar también lo suyo. Sin el bloqueo del lote, deshacer acababa antes y sus 5 movimientos se
    quedaban, de una importación ya deshecha."""
    hogar, roles, cuenta = escenario
    imp = Importacion.objects.get(pk=subir(hogar, roles["miembro"], cuenta).data["id"])
    ids = list(imp.filas.values_list("pk", flat=True))
    Importacion.objects.filter(pk=imp.pk).update(estado=E.IMPORTANDO)
    dentro = threading.Event()
    reconocer = services.reconocer_comercio

    def reconocer_despacio(hogar, concepto):
        if not dentro.is_set():
            dentro.set()
            time.sleep(0.5)  # el lote, a mitad: ha leído el estado y aún no ha hecho commit
        return reconocer(hogar, concepto)

    mocker.patch.object(services, "reconocer_comercio", reconocer_despacio)

    def lote():
        try:
            services.importar_lote(imp.pk, ids)
        finally:
            connection.close()

    def deshacer():
        try:
            Importacion.objects.filter(pk=imp.pk).update(estado=E.ERROR)  # otro lote falló entretanto
            services.deshacer(Importacion.objects.get(pk=imp.pk))
        finally:
            connection.close()

    a = threading.Thread(target=lote)
    a.start()
    assert dentro.wait(5)
    b = threading.Thread(target=deshacer)
    b.start()
    a.join(10)
    b.join(10)

    assert Importacion.objects.get(pk=imp.pk).estado == E.DESHECHA
    assert not Movimiento.objects.filter(cuenta=cuenta).exists()
