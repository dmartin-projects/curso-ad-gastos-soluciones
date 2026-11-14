from django.db import migrations

# ⚠️ En una migración de datos se usan los modelos HISTÓRICOS (apps.get_model), nunca los importados:
# el código de finanzas/models.py puede cambiar en el futuro y esta migración debe seguir funcionando.
# Por lo mismo, la lista va COPIADA (congelada) y no importada de services/categorias.py: un hogar anterior a esta
# migración queda igual que uno creado hoy (con sus subcategorías y sus categorías de ingresos), y si mañana cambia
# la lista del service, esta sigue haciendo lo que hizo el día que se escribió.
CATEGORIAS = [
    ("Supermercado", "#2e7d32", "shopping_cart", []),
    ("Hogar", "#6d4c41", "home", ["Alquiler / hipoteca", "Luz", "Agua", "Gas", "Internet y móvil"]),
    ("Transporte", "#1565c0", "directions_car", ["Combustible", "Transporte público", "Parking"]),
    ("Restaurantes", "#ef6c00", "restaurant", []),
    ("Salud", "#c62828", "medical_services", ["Farmacia"]),
    ("Ocio", "#8e24aa", "theaters", ["Suscripciones", "Viajes"]),
    ("Ropa", "#ad1457", "checkroom", []),
    ("Educación", "#00838f", "school", []),
    ("Otros", "#607d8b", "category", []),
]
INGRESOS = [("Nómina", "#1b5e20", "payments"), ("Otros ingresos", "#33691e", "savings")]


def crear(apps, schema_editor):
    Hogar = apps.get_model("hogares", "Hogar")
    Categoria = apps.get_model("finanzas", "Categoria")
    for hogar in Hogar.objects.filter(categorias__isnull=True).iterator():
        for orden, (nombre, color, icono, hijas) in enumerate(CATEGORIAS):
            padre = Categoria.objects.create(hogar=hogar, nombre=nombre, color=color, icono=icono, orden=orden)
            Categoria.objects.bulk_create(
                Categoria(hogar=hogar, padre=padre, nombre=h, color=color, icono=icono, orden=i)
                for i, h in enumerate(hijas)
            )
        Categoria.objects.bulk_create(
            Categoria(hogar=hogar, nombre=n, color=c, icono=i, orden=len(CATEGORIAS) + k, es_ingreso=True)
            for k, (n, c, i) in enumerate(INGRESOS)
        )


class Migration(migrations.Migration):
    dependencies = [("finanzas", "0001_initial"), ("hogares", "0001_initial")]
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
