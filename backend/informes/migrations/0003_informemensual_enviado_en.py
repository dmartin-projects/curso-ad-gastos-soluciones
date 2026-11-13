from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("informes", "0002_informe_anual"),
    ]

    operations = [
        migrations.AddField(
            model_name="informemensual",
            name="enviado_en",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
