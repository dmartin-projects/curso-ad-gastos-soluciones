from django.db import migrations

# Lo mismo que 0003 con la categoría, para las otras dos FK de un movimiento que apuntan a algo de un hogar:
# - la cuenta: ON DELETE RESTRICT, como la FK de Django (una cuenta con movimientos no se borra);
# - el comercio, que desde 0006-0008 también es de un hogar: ON DELETE SET NULL (comercio_id), solo esa columna.
# Así un update(cuenta=…) o update(comercio=…) con algo de otro hogar no entra, aunque se salte clean() y el
# serializer: la frontera entre hogares, también en la base de datos.
SQL = """
ALTER TABLE finanzas_cuenta
    ADD CONSTRAINT cuenta_id_hogar_unico UNIQUE (id, hogar_id);
ALTER TABLE finanzas_movimiento
    ADD CONSTRAINT movimiento_cuenta_mismo_hogar
    FOREIGN KEY (cuenta_id, hogar_id) REFERENCES finanzas_cuenta (id, hogar_id)
    ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE finanzas_comercio
    ADD CONSTRAINT comercio_id_hogar_unico UNIQUE (id, hogar_id);
ALTER TABLE finanzas_movimiento
    ADD CONSTRAINT movimiento_comercio_mismo_hogar
    FOREIGN KEY (comercio_id, hogar_id) REFERENCES finanzas_comercio (id, hogar_id)
    ON DELETE SET NULL (comercio_id) DEFERRABLE INITIALLY DEFERRED;
"""
REVERSE = """
ALTER TABLE finanzas_movimiento DROP CONSTRAINT movimiento_comercio_mismo_hogar;
ALTER TABLE finanzas_comercio DROP CONSTRAINT comercio_id_hogar_unico;
ALTER TABLE finanzas_movimiento DROP CONSTRAINT movimiento_cuenta_mismo_hogar;
ALTER TABLE finanzas_cuenta DROP CONSTRAINT cuenta_id_hogar_unico;
"""


class Migration(migrations.Migration):
    dependencies = [("finanzas", "0008_comercio_unico_por_hogar")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
