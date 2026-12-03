# Crea la Convocatoria 2026 del programa Manejo Forestal Sustentable con datos parecidos a los reales.
#   docker compose exec backend python manage.py convocatoria_mfs
#   docker compose exec backend python manage.py convocatoria_mfs --abierta
#
# Los datos salen de docs/pruebas/Convocatoria_MFS_2026.pdf (documento de ejemplo del prototipo):
# publicada el 30 de enero de 2026, registro del 2 de febrero al 30 de abril de 2026 (Base QUINTA).
# Como hoy ya pasó el 30 de abril, la convocatoria aparece "cerrada". Con --abierta se amplía la
# clausura al 31 de diciembre (fin del ejercicio fiscal) para poder registrar solicitudes de prueba.
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from registro.models import Convocatoria, Programa

# En Docker, docs/ se monta en /docs (ver docker-compose.yml)
DOCS = Path(settings.BASE_DIR).parent / 'docs'
PDF_CONVOCATORIA = DOCS / 'pruebas' / 'Convocatoria_MFS_2026.pdf'
PDF_REGLAS = DOCS / 'reglas-operacion' / 'RO ManejoForestalSustentable.pdf'

APERTURA = date(2026, 2, 2)
CLAUSURA = date(2026, 4, 30)
CLAUSURA_AMPLIADA = date(2026, 12, 31)
PUBLICACION = date(2026, 1, 30)

# Resumen de las bases de la convocatoria; es el texto que ve el público en la lista de convocatorias
TEXTO = """\
La Protectora de Bosques del Estado de México (PROBOSQUE), con fundamento en las Reglas de Operación del \
Programa Manejo Forestal Sustentable (Gaceta del Gobierno, 27 de enero de 2026) y en el acuerdo \
CAS-MFS/04.EXT/001/2025 del Comité de Admisión y Seguimiento, CONVOCA a las personas propietarias y/o \
poseedoras de terrenos forestales susceptibles de aprovechamiento, y/o de centros de almacenamiento y \
transformación de materias primas forestales autorizados por la SEMARNAT o PROBOSQUE, a participar en el \
Programa Manejo Forestal Sustentable 2026.

Objetivo: apoyar la elaboración de estudios técnicos forestales, la certificación internacional FSC de manejo \
responsable y su mantenimiento.

Cobertura: los 125 municipios del Estado de México con predios forestales o centros de almacenamiento y \
transformación de materias primas forestales.

Montos (RO, numeral 7.2): Programa de Manejo Forestal maderable de $30,000.00 a $175,000.00 según la \
superficie; estudio técnico no maderable $25,000.00; Documento Técnico Unificado $175,000.00; UMA e Informe \
Preventivo $30,000.00 cada uno; certificación FSC grupal $600,000.00 y de cadena de custodia $140,000.00; \
mantenimiento de certificación $130,000.00 (grupal) y $95,600.00 (cadena de custodia); declaración de \
servicios ecosistémicos $20,000.00. Cada modalidad se apoya una sola vez por persona beneficiaria.

Registro: del 2 de febrero al 30 de abril de 2026, de lunes a viernes de 9:00 a 17:00 horas, en la \
Delegación Regional Forestal que corresponda al municipio del predio (RO, numeral 8.1.3). Si falta \
documentación, se cuenta con cinco días hábiles para entregarla.

Entrega del apoyo: estudios técnicos 70% tras la firma del contrato de adhesión y 30% con la bitácora de \
autorización del Programa de Manejo; certificación FSC 50% y 50%. Por transferencia electrónica.

Resultados: en probosque.edomex.gob.mx y en las Delegaciones Regionales Forestales."""


class Command(BaseCommand):
    help = 'Crea la Convocatoria 2026 de Manejo Forestal Sustentable con datos parecidos a los reales.'

    def add_arguments(self, parser):
        # Como el argv de Node: --abierta llega como opciones['abierta'] = True
        parser.add_argument(
            '--abierta', action='store_true',
            help='Amplía la clausura al 31/12/2026 para que la convocatoria quede abierta.',
        )

    def handle(self, *args, **opciones):
        for ruta in (PDF_CONVOCATORIA, PDF_REGLAS):
            if not ruta.exists():
                raise CommandError(f'No encuentro {ruta}. Revisa que docker-compose.yml monte ./docs en /docs.')

        programa = Programa.objects.get(clave='manejo-forestal')
        clausura = CLAUSURA_AMPLIADA if opciones['abierta'] else CLAUSURA

        # Si ya existe (se corrió antes), solo se actualiza la fecha de clausura: no se duplica
        existente = Convocatoria.objects.filter(programa=programa, fecha_apertura=APERTURA).first()
        if existente:
            existente.fecha_clausura = clausura
            existente.save(update_fields=['fecha_clausura'])
            self.stdout.write(self.style.WARNING(
                f'La convocatoria ya existía (id {existente.id}). Clausura: {clausura:%d/%m/%Y} '
                f'→ queda "{existente.estado}".'
            ))
            return

        convocatoria = Convocatoria(
            programa=programa,
            fecha_apertura=APERTURA,
            fecha_clausura=clausura,
            fecha_publicacion=PUBLICACION,
            texto=TEXTO,
        )
        # save=False: guarda el archivo en media/ pero todavía no el registro en la base
        with open(PDF_CONVOCATORIA, 'rb') as pdf:
            convocatoria.archivo_convocatoria.save(PDF_CONVOCATORIA.name, File(pdf), save=False)
        with open(PDF_REGLAS, 'rb') as pdf:
            convocatoria.reglas_operacion.save(PDF_REGLAS.name, File(pdf), save=False)
        convocatoria.full_clean()  # mismas reglas que la API (clausura después de la apertura)
        convocatoria.save()

        self.stdout.write(self.style.SUCCESS(
            f'Convocatoria creada (id {convocatoria.id}): {programa.nombre} {convocatoria.ejercicio}, '
            f'registro del {APERTURA:%d/%m/%Y} al {clausura:%d/%m/%Y} → "{convocatoria.estado}".'
        ))
