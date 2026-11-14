"""Módulo 72: la migración de datos 0002 deja a un hogar que ya existía con las mismas categorías que uno nuevo."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES, DESPUES = [("finanzas", "0001_initial")], [("finanzas", "0002_categorias_hogares_existentes")]


@pytest.mark.django_db(transaction=True)
def test_un_hogar_anterior_a_la_migracion_queda_como_uno_nuevo():
    from finanzas.services.categorias import crear_categorias_por_defecto
    from hogares.models import Hogar

    executor = MigrationExecutor(connection)
    executor.migrate(ANTES)
    apps = executor.loader.project_state(ANTES).apps  # modelos HISTÓRICOS
    viejo = apps.get_model("hogares", "Hogar").objects.create(nombre="De antes")

    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(DESPUES)
    Categoria = executor.loader.project_state(DESPUES).apps.get_model("finanzas", "Categoria")

    def categorias(hogar_id):
        filas = Categoria.objects.filter(hogar_id=hogar_id).values_list(
            "padre__nombre", "nombre", "color", "icono", "orden", "es_ingreso"
        )
        return sorted(filas, key=lambda f: (f[0] or "", f[1]))

    de_la_migracion = categorias(viejo.pk)

    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())  # y la base de datos, como la esperan los demás tests
    nuevo = Hogar.objects.create(nombre="De hoy")
    nuevo.categorias.all().delete()  # la signal ya las crea: se borran y se crean otra vez, para comparar sin ruido
    crear_categorias_por_defecto(nuevo)
    assert de_la_migracion == categorias(nuevo.pk)
