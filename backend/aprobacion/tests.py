# Pruebas de HU-2.1-01 (cotejo del expediente) y HU-2.4-01 (dictamen jurídico).
# Correr con: docker compose exec backend python manage.py test aprobacion
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from registro.models import Convocatoria, Documento, Programa, Solicitud
from registro.plazos import sumar_dias_habiles

from .models import Listado


MEDIA_PRUEBAS = tempfile.mkdtemp()  # los archivos de prueba no ensucian backend/media


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class FlujoAprobacionTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_PRUEBAS, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        hoy = timezone.localdate()
        self.convocatoria = Convocatoria.objects.create(
            programa=Programa.objects.get(clave='guardabosques'), texto='Prueba',
            fecha_apertura=hoy - timedelta(days=5), fecha_clausura=hoy + timedelta(days=60),
        )
        self.solicitud = Solicitud.objects.create(
            convocatoria=self.convocatoria, tipo_persona='Núcleo Agrario', nombres='Ejido',
            primer_apellido='Prueba', telefono='7221234567', correo='p@correo.mx', delegacion='Toluca',
        )

    def url(self, accion):
        return f'/api/expedientes/{self.solicitud.id}/{accion}/'

    def rechazar(self, faltantes='Falta la CURP.'):
        return self.client.post(self.url('rechazar'), {'faltantes': faltantes}, format='json')

    def dictaminar(self, resultado, observaciones=''):
        return self.client.post('/api/dictamenes/', {
            'solicitud': self.solicitud.id, 'tipo': 'JURIDICO',
            'resultado': resultado, 'observaciones': observaciones,
        }, format='json')

    # ---------- HU-2.1-01 ----------

    def test_aceptar_pasa_a_dictamen(self):
        r = self.client.post(self.url('aceptar'))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['estado'], 'EN_DICTAMEN')
        self.assertEqual(len(r.data['historial']), 2)

    def test_rechazar_exige_faltantes_y_da_cinco_dias_habiles(self):
        self.assertEqual(self.rechazar('').status_code, 400)
        r = self.rechazar()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['estado'], 'SUBSANACION')
        esperado = sumar_dias_habiles(timezone.localdate(), 5)
        self.assertEqual(r.data['limite_subsanacion'], esperado.isoformat())
        self.assertIn('Falta la CURP.', r.data['historial'][-1]['nota'])

    # Aviso por correo: durante las pruebas Django no manda correos, los guarda en mail.outbox

    def rechazar_con_aviso(self, faltantes):
        return self.client.post(self.url('rechazar'), {'faltantes': faltantes, 'notificar': True}, format='json')

    def test_con_documentos_incorrectos_manda_correo_al_solicitante(self):
        r = self.rechazar_con_aviso('- INE.pdf: está vencida\n- Escrituras.pdf: ilegible')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data['correo_enviado'])
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['p@correo.mx'])
        self.assertIn(self.solicitud.folio, correo.subject)
        self.assertIn('INE.pdf: está vencida', correo.body)
        self.assertIn(r.data['limite_subsanacion'][8:10], correo.body)  # el día del plazo

    def test_sin_notificar_no_manda_correo(self):
        self.assertEqual(self.rechazar().status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_si_el_rechazo_falla_no_manda_correo(self):
        self.assertEqual(self.rechazar_con_aviso('').status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    # ---------- HU-2.5-01 · Listado definitivo: estado BENEFICIARIO ----------

    def aprobar_listado(self, monto='25550.00', folio='PEG-2026-P001', techo='100000.00'):
        fila = {'id': self.solicitud.id, 'folio': self.solicitud.folio, 'resultado': 'APROBADA',
                'monto': monto, 'folioProyecto': folio}
        return self.client.post('/api/listados/aprobar/', {
            'convocatoria': self.convocatoria.id, 'techo': techo, 'comprometido': monto,
            'disponible': str(Decimal(techo) - Decimal(monto)), 'filas': [fila],
            'aprobadas': [{'solicitud': self.solicitud.id, 'folio_proyecto': folio, 'monto': monto}],
        }, format='json')

    def llevar_a_beneficiario(self):
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')
        r = self.aprobar_listado()
        self.assertEqual(r.status_code, 200, r.data)
        return r

    def test_aprobar_listado_la_vuelve_beneficiaria(self):
        r = self.llevar_a_beneficiario()
        self.assertEqual(r.data['sin_correo'], [])
        s = r.data['solicitudes'][0]
        self.assertEqual(s['estado'], 'BENEFICIARIO')
        self.assertEqual(s['folio_proyecto'], 'PEG-2026-P001')
        self.assertEqual(s['monto_aprobado'], '25550.00')
        self.assertEqual(s['fecha_aprobacion_comite'], timezone.localdate().isoformat())
        self.assertIn('Ya es persona beneficiaria', s['historial'][-1]['nota'])
        # Aparece en el filtro de beneficiarios de la API
        r = self.client.get('/api/solicitudes/?estado=BENEFICIARIO')
        self.assertEqual([x['folio'] for x in r.data], [self.solicitud.folio])

    def test_solo_se_aprueba_con_dictamen_favorable_y_todo_o_nada(self):
        self.client.post(self.url('aceptar'))  # en dictamen, todavía sin dictamen favorable
        r = self.aprobar_listado()
        self.assertEqual(r.status_code, 400)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'EN_DICTAMEN')
        self.assertIsNone(self.solicitud.folio_proyecto)

    def test_no_se_aprueba_una_solicitud_de_otra_convocatoria(self):
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')
        r = self.client.post('/api/listados/aprobar/', {
            'convocatoria': self.convocatoria.id + 999, 'techo': '10', 'comprometido': '1', 'disponible': '9', 'filas': [],
            'aprobadas': [{'solicitud': self.solicitud.id, 'folio_proyecto': 'X', 'monto': '1'}],
        }, format='json')
        self.assertEqual(r.status_code, 400)

    def test_reabrir_listado_quita_el_estatus_de_beneficiario(self):
        self.llevar_a_beneficiario()
        r = self.client.post('/api/listados/reabrir/', {'convocatoria': self.convocatoria.id}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['solicitudes'][0]['estado'], 'JURIDICO_FAVORABLE')
        self.assertIsNone(r.data['solicitudes'][0]['folio_proyecto'])
        self.assertIsNone(r.data['listado']['aprobado_el'])
        self.assertEqual(r.data['listado']['techo'], '100000.00')  # el techo se conserva para volver a aprobar
        # Se puede volver a aprobar con el mismo folio
        self.assertEqual(self.aprobar_listado().status_code, 200)

    # ---------- El listado vive en la base de datos ----------

    def test_borrador_y_listado_aprobado_quedan_en_la_base(self):
        r = self.client.post('/api/listados/guardar/', {
            'convocatoria': self.convocatoria.id, 'techo': '50000', 'montos': {str(self.solicitud.id): '25550'},
        }, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['montos'], {str(self.solicitud.id): '25550'})

        r = self.llevar_a_beneficiario()
        listado = r.data['listado']
        self.assertEqual(listado['aprobado_el'], timezone.localdate().isoformat())
        self.assertEqual(listado['comprometido'], '25550.00')
        self.assertEqual(listado['filas'][0]['folioProyecto'], 'PEG-2026-P001')
        self.assertEqual(len(self.client.get('/api/listados/').data), 1)
        # Aprobado ya no se puede editar
        r = self.client.post('/api/listados/guardar/', {'convocatoria': self.convocatoria.id, 'techo': '1'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_no_se_aprueba_mas_alla_del_techo_presupuestal(self):
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')
        r = self.aprobar_listado(monto='25550.00', techo='20000.00')
        self.assertEqual(r.status_code, 400)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'JURIDICO_FAVORABLE')  # todo o nada
        self.assertFalse(Listado.objects.filter(aprobado_el__isnull=False).exists())

    def test_importar_listado_del_navegador(self):
        self.llevar_a_beneficiario()
        Listado.objects.all().delete()  # como si la aprobación se hubiera hecho antes de existir el modelo
        navegador = {
            'convocatoria': self.convocatoria.id, 'techo': '100000', 'montos': {}, 'aprobado_el': '2026-11-20',
            'comprometido': '25550', 'disponible': '74450',
            'filas': [{'id': self.solicitud.id, 'resultado': 'APROBADA', 'folioProyecto': 'PEG-2026-P001'}],
        }
        r = self.client.post('/api/listados/importar/', navegador, format='json')
        self.assertEqual(r.data['aprobado_el'], '2026-11-20')  # cuadra con la base: se importa aprobado
        # Una segunda importación no pisa lo que ya está en la base
        r = self.client.post('/api/listados/importar/', {**navegador, 'techo': '1'}, format='json')
        self.assertEqual(r.data['techo'], '100000.00')

    def test_importar_listado_que_no_cuadra_queda_como_borrador(self):
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')  # nunca llegó a BENEFICIARIO en la base
        r = self.client.post('/api/listados/importar/', {
            'convocatoria': self.convocatoria.id, 'techo': '100000', 'aprobado_el': '2026-11-20',
            'filas': [{'id': self.solicitud.id, 'resultado': 'APROBADA', 'folioProyecto': 'PEG-2026-P001'}],
        }, format='json')
        self.assertIsNone(r.data['aprobado_el'])
        self.assertEqual(r.data['techo'], '100000.00')

    def test_no_se_reabre_si_ya_se_envio_el_contrato(self):
        self.llevar_a_beneficiario()
        self.enviar_contrato()
        r = self.client.post('/api/listados/reabrir/', {'convocatoria': self.convocatoria.id}, format='json')
        self.assertEqual(r.status_code, 400)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'BENEFICIARIO')

    # ---------- HU-2.7-01 · Contrato que estructura y valida Jurídico (en la base) ----------

    def generar_contrato(self, superficie='10', fundamento='RO numeral 10.1'):
        return self.client.post('/api/contratos/generar/', {
            'solicitud': self.solicitud.id, 'superficie': superficie, 'fundamento': fundamento,
        }, format='json')

    def test_juridico_genera_y_valida_el_contrato_en_la_base(self):
        self.assertEqual(self.generar_contrato().status_code, 400)  # todavía no es beneficiaria
        self.llevar_a_beneficiario()
        r = self.generar_contrato()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['generado_el'], timezone.localdate().isoformat())
        self.assertIsNone(r.data['validado_el'])

        r = self.client.post('/api/contratos/validar/', {'solicitud': self.solicitud.id, 'validado': True}, format='json')
        self.assertEqual(r.data['validado_el'], timezone.localdate().isoformat())
        self.assertEqual(self.generar_contrato(superficie='5').status_code, 400)  # validado: no se edita
        r = self.client.post('/api/contratos/validar/', {'solicitud': self.solicitud.id, 'validado': False}, format='json')
        self.assertIsNone(r.data['validado_el'])
        self.assertEqual(self.generar_contrato(superficie='5').data['superficie'], '5.00')
        self.assertEqual(len(self.client.get('/api/contratos/').data), 1)

    def test_contrato_revisa_superficie_y_fundamento(self):
        self.llevar_a_beneficiario()
        self.solicitud.datos_programa = {**self.solicitud.datos_programa, 'superficie': '12'}
        self.solicitud.save(update_fields=['datos_programa'])
        r = self.generar_contrato(superficie='15')
        self.assertEqual(r.status_code, 400)
        self.assertIn('12 ha', str(r.data['superficie']))
        self.assertEqual(self.generar_contrato(superficie='0').status_code, 400)
        self.assertEqual(self.generar_contrato(fundamento='   ').status_code, 400)
        self.assertEqual(self.generar_contrato(superficie='12').status_code, 200)

    def test_importar_contrato_del_navegador(self):
        self.llevar_a_beneficiario()
        r = self.client.post('/api/contratos/importar/', {
            'solicitud': self.solicitud.id, 'superficie': '10', 'fundamento': 'RO', 'generado_el': '2026-11-25',
            'validado_el': '2026-11-26',
        }, format='json')
        self.assertEqual(r.data['validado_el'], '2026-11-26')
        # No pisa lo que ya está en la base, y descarta lo que no cumple las reglas
        r = self.client.post('/api/contratos/importar/', {'solicitud': self.solicitud.id, 'superficie': '1', 'fundamento': 'X'}, format='json')
        self.assertEqual(r.data['superficie'], '10.00')

    # ---------- HU-2.7-01 · Envío del contrato de adhesión ----------

    def enviar_contrato(self, archivo=None):
        archivo = archivo or SimpleUploadedFile('Contrato.pdf', b'%PDF-1.4 contrato', content_type='application/pdf')
        return self.client.post(self.url('enviar-contrato'), {
            'contrato': archivo, 'numero': 'CA-PEG-2026-P001', 'folio_proyecto': 'PEG-2026-P001',
        }, format='multipart')

    def test_contrato_llega_al_correo_con_pdf_y_notificacion(self):
        self.llevar_a_beneficiario()
        mail.outbox.clear()  # quita el correo de alta del Comité
        r = self.enviar_contrato()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['p@correo.mx'])
        self.assertIn('Ya forma parte del programa', correo.subject)
        self.assertIn('forma parte del programa Guardabosques', correo.body)
        nombre, contenido, tipo = correo.attachments[0]
        self.assertEqual((nombre, tipo), ('Contrato_CA-PEG-2026-P001.pdf', 'application/pdf'))
        self.assertEqual(contenido, b'%PDF-1.4 contrato')
        # Queda en el historial, pero el estado no cambia
        self.assertEqual(r.data['estado'], 'BENEFICIARIO')
        self.assertEqual(r.data['historial'][-1]['evento'], 'CONTRATO_ENVIADO')

    def test_no_se_envia_contrato_si_no_es_beneficiario(self):
        self.client.post(self.url('aceptar'))  # cotejada, pero sin dictamen
        self.assertEqual(self.enviar_contrato().status_code, 400)
        self.dictaminar('FAVORABLE')  # con dictamen, pero sin listado definitivo
        self.assertEqual(self.enviar_contrato().status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_el_contrato_debe_ser_pdf(self):
        self.llevar_a_beneficiario()
        r = self.enviar_contrato(SimpleUploadedFile('contrato.docx', b'x'))
        self.assertEqual(r.status_code, 400)
        self.assertIn('contrato', r.data)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', EMAIL_HOST='servidor.invalido', EMAIL_PORT=1)
    def test_si_el_correo_falla_no_se_anota_en_el_historial(self):
        self.llevar_a_beneficiario()
        with self.assertLogs('aprobacion.views', level='ERROR'):
            r = self.enviar_contrato()
        self.assertEqual(r.status_code, 503)
        self.solicitud.refresh_from_db()
        self.assertNotIn('evento', self.solicitud.historial[-1])

    def test_plazo_de_subsanacion_no_pasa_del_cierre(self):
        self.convocatoria.fecha_clausura = timezone.localdate() + timedelta(days=1)
        self.convocatoria.save()
        r = self.rechazar()
        self.assertEqual(r.data['limite_subsanacion'], self.convocatoria.fecha_clausura.isoformat())

    def test_reenviar_regresa_a_cotejo_pero_no_si_vencio(self):
        self.rechazar()
        r = self.client.post(f'/api/solicitudes/{self.solicitud.id}/reenviar/')
        self.assertEqual(r.data['estado'], 'RECIBIDA')
        # Se vuelve a rechazar y se simula que el plazo ya pasó
        self.rechazar()
        Solicitud.objects.filter(pk=self.solicitud.pk).update(limite_subsanacion=timezone.localdate() - timedelta(days=1))
        r = self.client.post(f'/api/solicitudes/{self.solicitud.id}/reenviar/')
        self.assertEqual(r.status_code, 400)

    def documentos(self):
        return list(self.solicitud.documentos.order_by('tipo').values_list('tipo', 'archivo'))

    def test_reenviar_sustituye_los_documentos_del_mismo_tipo(self):
        Documento.objects.create(solicitud=self.solicitud, tipo='curp', archivo=SimpleUploadedFile('curp_vieja.pdf', b'%PDF'))
        Documento.objects.create(solicitud=self.solicitud, tipo='ine', archivo=SimpleUploadedFile('ine.pdf', b'%PDF'))
        self.rechazar()
        r = self.client.post(f'/api/solicitudes/{self.solicitud.id}/reenviar/', {
            'curp': SimpleUploadedFile('curp_nueva.pdf', b'%PDF'),
        }, format='multipart')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['estado'], 'RECIBIDA')
        # Django agrega un sufijo al nombre si ya existe un archivo igual: se comparan solo los inicios
        nombres = sorted(d['nombre'] for d in r.data['documentos'])
        self.assertEqual(len(nombres), 2)
        self.assertTrue(nombres[0].startswith('curp_nueva'))
        self.assertTrue(nombres[1].startswith('ine'))  # la INE no se tocó

    def test_reenviar_con_poligono_ilegible_no_cambia_nada(self):
        Documento.objects.create(solicitud=self.solicitud, tipo='curp', archivo=SimpleUploadedFile('curp.pdf', b'%PDF'))
        self.rechazar()
        antes = self.documentos()
        r = self.client.post(f'/api/solicitudes/{self.solicitud.id}/reenviar/', {
            'curp': SimpleUploadedFile('curp_nueva.pdf', b'%PDF'),
            'validacionSig': SimpleUploadedFile('predio.kml', b'esto no es un kml'),
        }, format='multipart')
        self.assertEqual(r.status_code, 400)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'SUBSANACION')
        self.assertEqual(self.documentos(), antes)  # transaction.atomic deshizo el reemplazo de la CURP

    def test_no_se_agregan_documentos_despues_del_cotejo(self):
        self.client.post(self.url('aceptar'))
        r = self.client.post('/api/documentos/', {
            'solicitud': self.solicitud.id, 'tipo': 'curp', 'archivo': SimpleUploadedFile('curp.pdf', b'%PDF'),
        }, format='multipart')
        self.assertEqual(r.status_code, 400)

    def test_no_se_acepta_dos_veces(self):
        self.client.post(self.url('aceptar'))
        self.assertEqual(self.client.post(self.url('aceptar')).status_code, 400)

    # ---------- HU-2.4-01 ----------

    def test_dictamen_favorable(self):
        self.client.post(self.url('aceptar'))
        r = self.dictaminar('FAVORABLE', 'Escrituras en regla.')
        self.assertEqual(r.status_code, 201, r.data)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'JURIDICO_FAVORABLE')
        self.assertIn('Escrituras en regla.', self.solicitud.historial[-1]['nota'])

    def crear_cuenta(self, correo='p@correo.mx', folio=None):
        return self.client.post('/api/cuentas/beneficiarios/registrar/', {
            'folio': folio or self.solicitud.folio, 'correo': correo, 'clave': 'clave-segura',
        }, format='json')

    def test_al_aprobar_el_comite_llega_el_correo_con_el_folio_para_crear_la_cuenta(self):
        self.llevar_a_beneficiario()
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['p@correo.mx'])
        self.assertIn('ya es persona beneficiaria', correo.subject)
        self.assertIn(f'Folio de solicitud: {self.solicitud.folio}', correo.body)
        self.assertIn('Folio de proyecto: PEG-2026-P001', correo.body)
        self.assertIn(f'/registrar-beneficiario?folio={self.solicitud.folio}', correo.body)

    def test_si_el_correo_de_alta_falla_la_aprobacion_se_conserva(self):
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')
        with patch('aprobacion.notificaciones.send_mail', side_effect=OSError('SMTP caído')):
            r = self.aprobar_listado()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['sin_correo'], [self.solicitud.folio])
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'BENEFICIARIO')

    def test_la_cuenta_es_solo_para_beneficiarios_y_queda_ligada_al_folio(self):
        self.assertEqual(self.crear_cuenta(folio='SIN-2026-0001').status_code, 400)  # folio inexistente
        self.client.post(self.url('aceptar'))
        self.dictaminar('FAVORABLE')
        self.assertEqual(self.crear_cuenta().status_code, 400)  # dictamen favorable, pero sin Comité

        self.aprobar_listado()
        r = self.crear_cuenta()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['usuario']['folio'], self.solicitud.folio)
        self.assertTrue(r.data['token'])
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.usuario.email, 'p@correo.mx')

        # Inicia sesión con correo y contraseña
        r = self.client.post('/api/cuentas/beneficiarios/ingresar/', {'correo': 'p@correo.mx', 'clave': 'clave-segura'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['usuario']['folio'], self.solicitud.folio)
        r = self.client.post('/api/cuentas/beneficiarios/ingresar/', {'correo': 'p@correo.mx', 'clave': 'otra-clave'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_beneficiario_no_crea_dos_cuentas_ni_con_otro_correo(self):
        self.llevar_a_beneficiario()
        self.assertEqual(self.crear_cuenta(correo='otro@correo.mx').status_code, 400)  # no coincide
        r = self.crear_cuenta()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['usuario']['rol'], 'solicitante')
        r = self.crear_cuenta()  # segunda cuenta para el mismo folio
        self.assertEqual(r.status_code, 400)

    def test_desfavorable_exige_motivo_y_queda_no_factible(self):
        self.client.post(self.url('aceptar'))
        self.assertEqual(self.dictaminar('DESFAVORABLE').status_code, 400)
        r = self.dictaminar('DESFAVORABLE', 'El acta de asamblea no está vigente.')
        self.assertEqual(r.status_code, 201, r.data)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado, 'NO_FACTIBLE')

    def test_no_se_dictamina_sin_cotejo(self):
        r = self.dictaminar('FAVORABLE')  # la solicitud sigue RECIBIDA
        self.assertEqual(r.status_code, 400)
        self.assertFalse(self.solicitud.dictamenes.exists())

    def test_plazos_en_la_api(self):
        r = self.client.get(f'/api/solicitudes/{self.solicitud.id}/')
        registro = self.solicitud.fecha_registro
        self.assertEqual(r.data['limite_aviso_faltantes'], (registro + timedelta(days=10)).isoformat())
        self.assertEqual(r.data['fecha_limite_dictamen'], sumar_dias_habiles(registro, 45).isoformat())


# ---------- HU-2.3-01 · Dictamen técnico de Manejo Forestal Sustentable ----------

def cuadro(lon, lat, lado=0.01):
    """Polígono cuadrado de prueba cerca de Toluca. 0.01° de lado ≈ 1 km → unas 110 ha."""
    from django.contrib.gis.geos import MultiPolygon, Polygon
    return MultiPolygon(Polygon((
        (lon, lat), (lon + lado, lat), (lon + lado, lat + lado), (lon, lat + lado), (lon, lat),
    )), srid=4326)


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class DictamenTecnicoMfsTests(APITestCase):
    def setUp(self):
        hoy = timezone.localdate()
        self.convocatoria = Convocatoria.objects.create(
            programa=Programa.objects.get(clave='manejo-forestal'), texto='Prueba MFS',
            fecha_apertura=hoy - timedelta(days=5), fecha_clausura=hoy + timedelta(days=60),
        )
        self.solicitud = self.crear_solicitud(cuadro(-99.70, 19.30))

    def crear_solicitud(self, poligono, correo='mfs@correo.mx'):
        solicitud = Solicitud.objects.create(
            convocatoria=self.convocatoria, tipo_persona='Núcleo Agrario', nombres='Ejido', primer_apellido='MFS',
            telefono='7221234567', correo=correo, delegacion='Toluca', poligono=poligono,
            datos_programa={'estudiosTecnicos': ['Maderable'], 'superficiePredio': 110,
                            'gruposPrioritarios': ['Repatriadas']},
        )
        solicitud.aceptar_expediente()  # cotejo de la delegación: queda EN_DICTAMEN
        return solicitud

    def todo_si(self):
        from aprobacion.criterios_mfs import TABLAS
        return {'ETF': {str(c[0]): True for c in TABLAS['ETF']['criterios']}}

    def tecnico(self, resultado='FAVORABLE', solicitud=None, arbolada='80', evaluacion=None, observaciones=''):
        return self.client.post('/api/dictamenes/', {
            'solicitud': (solicitud or self.solicitud).id, 'tipo': 'TECNICO', 'resultado': resultado,
            'superficie_arbolada': arbolada, 'evaluacion': evaluacion if evaluacion is not None else self.todo_si(),
            'observaciones': observaciones,
        }, format='json')

    def juridico(self, resultado='FAVORABLE'):
        return self.client.post('/api/dictamenes/', {
            'solicitud': self.solicitud.id, 'tipo': 'JURIDICO', 'resultado': resultado,
            'observaciones': 'Motivo' if resultado == 'DESFAVORABLE' else '',
        }, format='json')

    def estado(self):
        self.solicitud.refresh_from_db()
        return self.solicitud.estado

    def test_la_evaluacion_trae_la_tabla_la_superficie_y_las_sugerencias(self):
        r = self.client.get(f'/api/dictamenes/evaluacion-tecnica/?solicitud={self.solicitud.id}')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual([t['clave'] for t in r.data['tablas']], ['ETF'])
        criterios = {c['numero']: c for c in r.data['tablas'][0]['criterios']}
        self.assertEqual(len(criterios), 17)
        self.assertTrue(criterios[7]['automatico'])      # sobreposición: la contesta PostGIS
        self.assertTrue(criterios[7]['valor'])           # no hay otro predio encimado
        self.assertTrue(criterios[16]['sugerido'])       # marcó "Repatriadas" en el formulario
        self.assertGreater(r.data['superficie_total'], 100)  # ~110 ha calculadas del polígono
        self.assertEqual(r.data['superficie_minima'], 7)

    def test_hacen_falta_los_dos_dictamenes_favorables_en_cualquier_orden(self):
        r = self.tecnico()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(float(r.data['puntaje']), 100.0)
        self.assertEqual(self.estado(), 'EN_DICTAMEN')  # falta el jurídico
        self.assertIn('Falta el dictamen jurídico', self.solicitud.historial[-1]['nota'])
        self.assertEqual(self.juridico().status_code, 201)
        self.assertEqual(self.estado(), 'JURIDICO_FAVORABLE')

        # Al revés: primero el jurídico
        otra = self.crear_solicitud(cuadro(-99.50, 19.10), 'otra@correo.mx')
        self.solicitud = otra
        self.juridico()
        self.assertEqual(self.estado(), 'EN_DICTAMEN')
        self.assertIn('Falta el dictamen técnico', self.solicitud.historial[-1]['nota'])
        self.tecnico()
        self.assertEqual(self.estado(), 'JURIDICO_FAVORABLE')
        r = self.client.get(f'/api/solicitudes/{otra.id}/')
        self.assertEqual({d['tipo'] for d in r.data['dictamenes']}, {'TECNICO', 'JURIDICO'})

    def test_tecnico_desfavorable_queda_no_factible(self):
        self.assertEqual(self.tecnico('DESFAVORABLE').status_code, 400)  # sin motivo
        r = self.tecnico('DESFAVORABLE', observaciones='Sin superficie arbolada aprovechable.')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.estado(), 'NO_FACTIBLE')

    def test_hay_que_contestar_todos_los_criterios(self):
        evaluacion = self.todo_si()
        del evaluacion['ETF']['3']
        r = self.tecnico(evaluacion=evaluacion)
        self.assertEqual(r.status_code, 400)
        self.assertIn('evaluacion', r.data)
        self.assertEqual(self.tecnico(arbolada=None).status_code, 400)  # pidió PMF: la superficie arbolada es obligatoria

    def test_superficie_arbolada_minima_y_maxima(self):
        r = self.tecnico(arbolada='6')  # PMF: más de 7 ha (RO 7.2)
        self.assertEqual(r.status_code, 400)
        self.assertIn('7', str(r.data['superficie_arbolada']))
        self.assertEqual(self.tecnico(arbolada='500').status_code, 400)  # más que el polígono
        r = self.tecnico('DESFAVORABLE', arbolada='6', observaciones='Menos de 7 ha arboladas.')
        self.assertEqual(r.status_code, 201, r.data)

    def test_la_sobreposicion_la_detecta_postgis_y_baja_el_puntaje(self):
        encimada = self.crear_solicitud(cuadro(-99.695, 19.305), 'vecina@correo.mx')  # se encima con la primera
        r = self.tecnico(solicitud=encimada)  # manda "Sí, no tiene sobreposición", pero el sistema lo corrige
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['sobreposiciones'], [self.solicitud.folio])
        self.assertFalse(r.data['evaluacion']['ETF']['7'])
        self.assertEqual(float(r.data['puntaje']), 99.0)  # criterio 7: Sí = 4, No = 3

    def test_no_se_emite_dos_veces_ni_para_otro_programa(self):
        self.tecnico()
        self.assertEqual(self.tecnico().status_code, 400)
        peg = Convocatoria.objects.create(
            programa=Programa.objects.get(clave='guardabosques'), texto='PEG',
            fecha_apertura=self.convocatoria.fecha_apertura, fecha_clausura=self.convocatoria.fecha_clausura,
        )
        otra = Solicitud.objects.create(
            convocatoria=peg, tipo_persona='Núcleo Agrario', nombres='Ejido', primer_apellido='PEG',
            telefono='7221234567', correo='peg@correo.mx', delegacion='Toluca',
        )
        otra.aceptar_expediente()
        self.assertEqual(self.tecnico(solicitud=otra).status_code, 400)
