# Estadísticas en la terminal: cómo se suman los montos por programa y cómo va el Comité.
#   docker compose exec backend python manage.py estadisticas
# Usa la misma función que la pantalla "Cierre → Informe estadístico" (GET /api/cierres/estadisticas/),
# así lo que ves aquí y lo que ve la Presidencia en React siempre coincide.
from django.core.management.base import BaseCommand
from django.db.models import Count, Q

from cierre.models import MIEMBROS_COMITE, RevisionComite
from cierre.views import estadisticas


class Command(BaseCommand):
    help = 'Muestra por programa solicitudes, beneficiarias, monto aprobado, pagado y cerrados, y el avance del Comité.'

    def handle(self, *args, **opciones):
        filas = estadisticas()
        self.stdout.write(self.style.MIGRATE_HEADING('Montos por programa'))
        self.stdout.write(f"{'Programa':<45}{'Solic.':>7}{'Benef.':>7}{'Aprobado':>16}{'Pagado':>16}{'Por pagar':>16}{'Cerr.':>6}")
        for f in filas:
            self.stdout.write(
                f"{f['programa'][:44]:<45}{f['solicitudes']:>7}{f['beneficiarias']:>7}"
                f"{f['monto_aprobado']:>16,.2f}{f['monto_pagado']:>16,.2f}"
                f"{f['monto_aprobado'] - f['monto_pagado']:>16,.2f}{f['cerrados']:>6}"
            )
        total = lambda campo: sum(f[campo] for f in filas)  # noqa: E731 (una suma de columna)
        self.stdout.write(self.style.SUCCESS(
            f"{'TOTAL':<45}{total('solicitudes'):>7}{total('beneficiarias'):>7}{total('monto_aprobado'):>16,.2f}"
            f"{total('monto_pagado'):>16,.2f}{total('monto_aprobado') - total('monto_pagado'):>16,.2f}{total('cerrados'):>6}"
        ))

        self.stdout.write(self.style.MIGRATE_HEADING('\nCola del Comité (expedientes asignados por integrante)'))
        cargas = {r['miembro']: r for r in RevisionComite.objects.values('miembro').annotate(
            total=Count('pk'), revisadas=Count('pk', filter=Q(revisada_el__isnull=False)),
            en_contra=Count('pk', filter=Q(voto='EN_CONTRA')))}
        for m in MIEMBROS_COMITE:
            correo, nombre = m['correo'], m['nombre']
            c = cargas.get(correo, {'total': 0, 'revisadas': 0, 'en_contra': 0})
            self.stdout.write(f"  {nombre:<35} {c['revisadas']:>3} de {c['total']:<3} revisados · {c['en_contra']} en contra")
