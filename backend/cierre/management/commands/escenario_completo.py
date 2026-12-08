# Escenario completo de principio a fin: una solicitud recorre TODO el trámite usando la API real,
# igual que lo haría React (registro → cotejo → visita de campo → dictámenes → cola del Comité → listado →
# contrato → firma del beneficiario → datos bancarios → formalización → ministraciones (nómina) → reportes →
# inspección / verificación final → cierre). Sirve para revisar cada programa y para ver cómo se suman los montos.
#
#   docker compose exec backend python manage.py escenario_completo                     (los 6 programas)
#   docker compose exec backend python manage.py escenario_completo --programa restauracion
#
# Analogía con Node: es como un script de "supertest" que llama a la API paso por paso, pero sobre la base real.
# Crea su propia convocatoria ("Escenario completo") para no tocar los listados de las demás. Los correos son
# @datos-prueba.mx, como los de datos_prueba. Cada corrida agrega un expediente nuevo; no borra nada.
import json
import logging
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from rest_framework.test import APIClient

from cierre.models import RevisionComite
from registro.geo import leer_poligono_subido
from registro.management.commands.datos_prueba import SOLICITUDES, clabe_de_prueba
from registro.models import Convocatoria, Programa, Solicitud

# PNG de 1×1 píxel: la "fotografía" de la visita de campo
PNG = bytes.fromhex(
    '89504e470d0a1a0a0000000d4948445200000001000000010806000000'
    '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082'
)
PROGRAMAS = ['guardabosques', 'restauracion', 'manejo-forestal', 'plantaciones', 'capturando-carbono',
             'servicios-ambientales']
DATOS_EXTRA = {  # lo que el formulario de React agrega y datos_prueba no trae
    'restauracion': {'beneficiadoOtroPrograma': 'No'},
}


def pdf(nombre='documento.pdf'):
    return SimpleUploadedFile(nombre, b'%PDF-1.4\n%%EOF', content_type='application/pdf')


def predio_geojson(n):
    """Un cuadro de ~9 ha cerca de Amecameca, recorrido según n para que no se encime con otros predios
    (la regla de sobreposiciones, RO RHF 8.1.9 b, rechazaría dos solicitudes en el mismo terreno)."""
    x, y, lado = -98.80 + (n % 50) * 0.004, 19.10 + (n // 50) * 0.004, 0.0028
    anillo = [[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]
    texto = json.dumps({'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {}, 'geometry': {'type': 'Polygon', 'coordinates': [anillo]}}]})
    return SimpleUploadedFile('predio.geojson', texto.encode(), content_type='application/geo+json')


def contestar_todo(tablas):
    """{tabla: {criterio: True}} respetando lo que el sistema ya contestó (automático)."""
    return {t['clave']: {c['numero']: (c['valor'] if c.get('automatico') else True) for c in t['criterios']}
            for t in tablas}


class Command(BaseCommand):
    help = 'Recorre un expediente de principio a fin por la API para cada programa y muestra los montos.'

    def add_arguments(self, parser):
        parser.add_argument('--programa', choices=PROGRAMAS, help='Solo este programa (por omisión, los 6).')

    def handle(self, *args, **opciones):
        # Los correos (aviso de pago, contrato...) se guardan en memoria para no llenar la consola
        settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
        logging.getLogger('django.request').setLevel(logging.CRITICAL)  # los 400 ya los explica cada paso
        programas = [opciones['programa']] if opciones['programa'] else PROGRAMAS
        resumen = []
        for clave in programas:
            self.stdout.write(self.style.MIGRATE_HEADING(f'\n=== {Programa.objects.get(clave=clave).nombre} ==='))
            try:
                resumen.append(self.recorrer(clave))
            except CommandError as error:
                self.stdout.write(self.style.ERROR(f'  ✗ Se detuvo: {error}'))
                resumen.append({'programa': clave, 'folio': '-', 'aprobado': 0, 'pagado': 0, 'cerrado': 'NO (ver arriba)'})
        self.stdout.write(self.style.MIGRATE_HEADING('\n=== Resumen ==='))
        for r in resumen:
            self.stdout.write(f"  {r['programa']:<22} {r['folio']:<22} aprobado ${r['aprobado']:>12,.2f}   "
                              f"pagado ${r['pagado']:>12,.2f}   cerrado: {r['cerrado']}")

    # ----- ayudantes -----

    def paso(self, texto, respuesta, esperado=(200, 201)):
        """Revisa el código HTTP: si la API rechaza el paso, se detiene y muestra el motivo (lo que vería React)."""
        if respuesta.status_code not in esperado:
            datos = getattr(respuesta, 'data', None) or respuesta.content[:300]
            raise CommandError(f'{texto}: HTTP {respuesta.status_code} {datos}')
        self.stdout.write(f'  ✓ {texto}')
        return getattr(respuesta, 'data', None)

    # ----- el recorrido -----

    def recorrer(self, clave):
        hoy = timezone.localdate()
        # En las pruebas Django solo acepta el host "testserver"; corriendo de verdad, "localhost"
        host = 'testserver' if 'testserver' in settings.ALLOWED_HOSTS else 'localhost'
        api = APIClient(HTTP_HOST=host)  # personal de PROBOSQUE (la API no pide sesión)
        beneficiario = APIClient(HTTP_HOST=host)  # con el token de su cuenta

        # 1. Convocatoria propia y solicitud (Módulo 1)
        convocatoria = Convocatoria.objects.create(
            programa=Programa.objects.get(clave=clave), texto='Escenario completo (comando escenario_completo)',
            fecha_apertura=hoy - timedelta(days=30), fecha_clausura=hoy + timedelta(days=60),
        )
        base = next(s for s in reversed(SOLICITUDES) if s['programa'] == clave)
        n = Solicitud.objects.filter(correo__startswith=f'escenario-{clave}').count() + 1
        correo = f'escenario-{clave}-{n}@datos-prueba.mx'
        solicitud = Solicitud(
            convocatoria=convocatoria, tipo_persona=base.get('tipo_persona', 'Núcleo Agrario'),
            nombres=base['nombres'], primer_apellido=base['primer_apellido'],
            segundo_apellido=base.get('segundo_apellido', ''), telefono='7221234567', correo=correo,
            delegacion=base['delegacion'], municipio=base['municipio'],
            datos_programa={**base['datos'], **DATOS_EXTRA.get(clave, {}), 'clabe': clabe_de_prueba('01218000099988877')},
        )
        solicitud.full_clean()
        solicitud.save()
        if True:  # HU-1.3-01: el polígono del predio (uno distinto por solicitud)
            solicitud.poligono = leer_poligono_subido(predio_geojson(solicitud.id))
            solicitud.ubicacion = solicitud.poligono.centroid
            solicitud.save(update_fields=['poligono', 'ubicacion'])
        sid = solicitud.id
        self.stdout.write(f'  ✓ Solicitud registrada: {solicitud.folio} ({correo})')

        # 2. Cotejo en ventanilla (HU-2.1-01)
        self.paso('Ventanilla acepta el expediente', api.post(f'/api/expedientes/{sid}/aceptar/'))

        # 3. Visita de campo (solo Restauración, HU-2.2-01): lista de campo, poligonal y fotos
        if clave == 'restauracion':
            guia = self.paso('Guía de la visita de campo', api.get(f'/api/diagnosticos/guia/?solicitud={sid}'))
            d = self.paso('Diagnóstico técnico de campo', api.post('/api/diagnosticos/registrar/', {
                'solicitud': sid, 'fecha_visita': hoy.isoformat(), 'tecnico': 'Ing. de campo (escenario)',
                'zona_climatica': 'TEMPLADA', 'tipo_vegetacion': 'Bosque de oyamel', 'cobertura_arborea': '25',
                'sobrevivencia': '80', 'observaciones': 'Sin novedad.', 'desviaciones': '',
                'respuestas': json.dumps(contestar_todo(guia['listas'])),
                'superficies': json.dumps({c['concepto']: float(c['pedidas']) for c in guia['conceptos']}),
                'archivo_poligono': predio_geojson(sid),
                'fotos': [SimpleUploadedFile('foto.png', PNG, content_type='image/png')],
            }, format='multipart'))
            self.stdout.write(f"    resultado {d['resultado']}, coincidencia con lo declarado {d['coincidencia']}%")

        # 4. Dictámenes: técnico (MFS y RHF) y jurídico (todos)
        r = api.get(f'/api/dictamenes/evaluacion-tecnica/?solicitud={sid}')
        if r.status_code == 200:
            ev = r.data
            datos = {'solicitud': sid, 'tipo': 'TECNICO', 'resultado': 'FAVORABLE',
                     'observaciones': 'Cumple los criterios técnicos.', 'evaluacion': contestar_todo(ev['tablas'])}
            if ev.get('pide_superficie_arbolada'):
                datos['superficie_arbolada'] = str(round(float(ev['superficie_total']) - 1, 2))  # menos que el polígono
            d = self.paso('Dictamen técnico favorable', api.post('/api/dictamenes/', datos, format='json'))
            self.stdout.write(f"    puntaje {d.get('puntaje')}")
        ev = self.paso('Lista del dictamen jurídico', api.get(f'/api/dictamenes/evaluacion-juridica/?solicitud={sid}'))
        self.paso('Dictamen jurídico favorable', api.post('/api/dictamenes/', {
            'solicitud': sid, 'tipo': 'JURIDICO', 'resultado': 'FAVORABLE', 'observaciones': 'Documentación en orden.',
            'evaluacion': contestar_todo(ev['tablas']),
        }, format='json'))

        # 5. Cola del Comité: se reparte y cada integrante vota
        api.get('/api/comite/cola/')
        for revision in RevisionComite.objects.filter(solicitud_id=sid, revisada_el__isnull=True):
            self.paso(f'Voto a favor de {revision.miembro}', api.post(
                f'/api/comite/cola/{revision.pk}/revisar/', {'voto': 'A_FAVOR', 'comentario': 'Cumple.'}, format='json'))

        # 6. Listado definitivo (HU-2.5-01): el monto sale de las RO
        solicitud.refresh_from_db()
        monto = Decimal(str(solicitud.apoyo.get('total') or 0)) if solicitud.apoyo else Decimal(0)
        if monto <= 0:
            monto = Decimal('100000')  # programas cuyo monto calcula el Comité en pantalla (por definir en el backend)
        folio_proyecto = f'{solicitud.folio}-E'
        self.paso(f'Comité aprueba el listado (${monto:,.2f})', api.post('/api/listados/aprobar/', {
            'convocatoria': convocatoria.id, 'techo': str(monto), 'comprometido': str(monto), 'disponible': '0',
            'filas': [], 'aprobadas': [{'solicitud': sid, 'folio_proyecto': folio_proyecto, 'monto': str(monto)}],
        }, format='json'))

        # 7. Cuenta del beneficiario, contrato, firma con botón, banco y formalización
        token = self.paso('Beneficiario crea su cuenta', api.post('/api/cuentas/beneficiarios/registrar/', {
            'folio': solicitud.folio, 'correo': correo, 'clave': 'probosque2026'}, format='json'))['token']
        beneficiario.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        # Jurídica genera y valida el contrato (HU-2.7-01); la superficie es la verificada en campo si la hay
        diagnostico = getattr(solicitud, 'diagnostico', None)
        superficie = (diagnostico.superficie_verificada() if diagnostico else None) or \
            (solicitud.datos_programa or {}).get('superficieTotal') or 1
        self.paso('Jurídica genera el contrato', api.post('/api/contratos/generar/', {
            'solicitud': sid, 'superficie': str(superficie), 'fundamento': 'Reglas de Operación vigentes.'}, format='json'))
        self.paso('Jurídica valida el contrato', api.post('/api/contratos/validar/', {
            'solicitud': sid, 'validado': True}, format='json'))
        self.paso('Comité envía el contrato de adhesión', api.post(f'/api/expedientes/{sid}/enviar-contrato/', {
            'contrato': pdf('contrato.pdf'), 'numero': f'CA-{folio_proyecto}', 'folio_proyecto': folio_proyecto,
        }, format='multipart'))
        firma = self.paso('Beneficiario firma con el botón', beneficiario.post('/api/firmas-contrato/mia/', {
            'acepto': 'true', 'contrato': pdf('contrato.pdf')}, format='multipart'))
        self.stdout.write(f"    huella SHA-256 {firma['firma']['huella'][:16]}…")
        self.paso('Beneficiario captura su CLABE', beneficiario.post('/api/cuentas-bancarias/mia/', {
            'clabe': clabe_de_prueba('01218000099988877'), 'titular': base['nombres'], 'banco': 'Banamex',
            'estado_cuenta': pdf('estado_cuenta.pdf')}, format='multipart'))
        self.paso('Comité formaliza el contrato', api.post('/api/formalizaciones/registrar/', {
            'solicitud': sid, 'fecha_limite_obligaciones': (hoy + timedelta(days=300)).isoformat()}, format='multipart'))

        # 8. Seguimiento: reporte mensual con el formato del sistema
        self.paso('Beneficiario envía su reporte mensual', beneficiario.post('/api/reportes/mios/', {
            'tipo': 'PERIODICO', 'periodo': hoy.strftime('%Y-%m'), 'actividades': 'Recorridos de vigilancia.',
            'archivo': pdf('reporte.pdf')}, format='multipart'))

        # 9. Ministraciones como nómina: se asigna el esquema y se paga una por una
        esquemas = self.paso('Esquemas de pago de las RO', api.get(f'/api/ministraciones/esquemas/?solicitud={sid}'))
        creadas = self.paso(f"Comité asigna el esquema {esquemas[0]['clave']}", api.post(
            '/api/ministraciones/asignar/', {'solicitud': sid, 'esquema': esquemas[0]['clave']}, format='json'))
        for i, m in enumerate(creadas):
            if i == len(creadas) - 1:
                self.obligaciones_finales(clave, api, beneficiario, sid, hoy)
            tipos = ['SOLICITUD_CHEQUE', 'RECIBO'] + (['ENTREGABLE'] if clave == 'manejo-forestal' and i == 1 else [])
            for tipo in tipos:
                self.paso(f"M{m['numero']}: soporte {tipo}", api.post(
                    f"/api/ministraciones/{m['id']}/soportes/", {'tipo': tipo, 'archivo': pdf(f'{tipo}.pdf')}, format='multipart'))
            self.paso(f"M{m['numero']}: Servicios Ambientales la turna", api.post(f"/api/ministraciones/{m['id']}/turnar/"))
            actual = api.get(f"/api/ministraciones/?solicitud={sid}").data
            importe = next(x['monto'] for x in actual if x['id'] == m['id'])
            self.paso(f"M{m['numero']}: Finanzas paga ${Decimal(importe):,.2f}", api.post(
                f"/api/ministraciones/{m['id']}/pagar/", {
                    'forma_pago': 'TRANSFERENCIA', 'importe': importe, 'referencia': f'RASTREO-{sid}-{m["numero"]}',
                    'pagada_el': hoy.isoformat(), 'comprobante': pdf('comprobante.pdf')}, format='multipart'))
            self.paso(f"M{m['numero']}: Ventanilla avisa que hay dinero", api.post(f"/api/ministraciones/{m['id']}/notificar/"))
        if len(creadas) == 1:  # pago único: las obligaciones finales van después
            self.obligaciones_finales(clave, api, beneficiario, sid, hoy)

        # 10. Cierre del expediente (HU-5.1-01)
        cierre = self.paso('Presidencia cierra el expediente', api.post('/api/cierres/cerrar/', {
            'solicitud': sid, 'acuerdo': f'CAS/{clave.upper()}/ESC/{n:02d}'}, format='json'))
        informe = cierre['informe']
        self.stdout.write(self.style.SUCCESS(
            f"  Aprobado ${informe['monto_aprobado']:,.2f} · pagado ${informe['total_pagado']:,.2f} "
            f"en {informe['ministraciones_pagadas']} ministración(es) · {informe['reportes']} reporte(s)"))
        return {'programa': clave, 'folio': folio_proyecto, 'aprobado': informe['monto_aprobado'],
                'pagado': informe['total_pagado'], 'cerrado': 'sí'}

    def obligaciones_finales(self, clave, api, beneficiario, sid, hoy):
        """Informe final del beneficiario + evaluación final (o verificación técnica final en Restauración)."""
        if getattr(self, '_finales', None) == sid:
            return
        self._finales = sid
        self.paso('Beneficiario envía su informe final', beneficiario.post('/api/reportes/mios/', {
            'tipo': 'FINAL', 'actividades': 'Se cumplieron las actividades del contrato.', 'archivo': pdf('final.pdf'),
        }, format='multipart'))
        if clave == 'restauracion':
            guia = self.paso('Guía de la verificación final', api.get(f'/api/verificaciones-finales/guia/?solicitud={sid}'))
            v = self.paso('Verificación técnica final en campo', api.post('/api/verificaciones-finales/registrar/', {
                'solicitud': sid, 'fecha_visita': hoy.isoformat(), 'tecnico': 'Ing. de campo (escenario)',
                'superficie_trabajada': str(guia.get('superficie_contratada') or 0), 'plantas_establecidas': '1000',
                'sobrevivencia': '85', 'respuestas': json.dumps({c['clave']: True for c in guia['lista']}), 'observaciones': '',
                'fotos': [SimpleUploadedFile('foto.png', PNG, content_type='image/png')],
            }, format='multipart'))
            self.stdout.write(f"    {v.get('resultado_texto')}: {v.get('porcentaje')}% de lo contratado")
        else:
            self.paso('Inspección de obligaciones finales (cumple)', api.post('/api/inspecciones/', {
                'solicitud': sid, 'modalidad': 'CAMPO', 'obligacion': 'FINAL', 'fecha': hoy.isoformat(),
                'resultado': 'CUMPLE', 'formato': pdf('fo-pb-509-a.pdf')}, format='multipart'))
