# HU-2.9-01: la persona beneficiaria adjunta la carátula de su estado de cuenta.
# La tabla está vacía (la cuenta bancaria no tenía API), así que el valor por omisión '' no se usa.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("aprobacion", "0005_merge_0003_dictamen_tecnico_0004_contrato"),
    ]

    operations = [
        migrations.AddField(
            model_name="cuentabancaria",
            name="estado_cuenta",
            field=models.FileField(default="", upload_to="cuentas/%Y/%m/"),
            preserve_default=False,
        ),
    ]
