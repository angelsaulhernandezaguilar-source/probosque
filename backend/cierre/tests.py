import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core import mail

from aprobacion.models import Dictamen
from finanzas.models import Ministracion
from finanzas.tests import BaseFinanzas
from registro.models import Documento
from seguimiento.models import Reporte
from seguimiento.tests import pdf

from .models import Certificado, Cierre, VerificacionFinal

COMPROMISOS = [{'texto': 'Utilizar el recurso para los fines otorgados.', 'cumplido': True},
               {'texto': 'Dar facilidades para las visitas de verificación.', 'cumplido': True}]


class BaseCierre(BaseFinanzas):
    """Persona beneficiaria con contrato formalizado y datos bancarios (BaseFinanzas)."""

    def informe_final(self):
        Reporte.objects.create(solicitud=self.solicitud, tipo=Reporte.Tipo.FINAL, actividades='Todo listo', archivo=pdf())

    def firmar(self, **cambios):
        datos = {
            'solicitud': self.solicitud.id, 'fecha': (self.hoy - timedelta(days=1)).isoformat(),
            'compromisos': json.dumps(COMPROMISOS), 'resultado': 'CUMPLE', 'observaciones': '',
            'firmante': 'Ing. Laura Pérez', 'cargo': 'Jefa de la Delegación', **cambios,
        }
        return self.client.post('/api/verificaciones-finales/firmar/', datos, format='multipart')

    def expediente_completo(self):
        """Lo que dejan los módulos 1 a 4: documentos, dictamen, ministraciones pagadas e informe final."""
        Documento.objects.create(solicitud=self.solicitud, tipo='curp', archivo=pdf('curp.pdf'))
        Dictamen.objects.bulk_create([Dictamen(solicitud=self.solicitud, resultado='FAVORABLE')])  # sin save(): no mueve el estado
        Ministracion.objects.create(solicitud=self.solicitud, numero=1, de_total=1, esquema='Único',
                                    monto=Decimal('25550'), importe=Decimal('25550'), estado=Ministracion.Estado.PAGADA)
        self.informe_final()
        r = self.firmar()
        self.assertEqual(r.status_code, 200, r.data)

    def cerrar(self, resultado='CONCLUIDO', observaciones=''):
        return self.client.post('/api/cierres/cerrar/', {'solicitud': self.solicitud.id, 'resultado': resultado,
                                                         'observaciones': observaciones}, format='json')


class VerificacionFinalTests(BaseCierre):
    """HU-5.2-01"""

    def test_sin_informe_final_no_se_verifica(self):
        r = self.firmar()
        self.assertEqual(r.status_code, 400)
        self.assertIn('informe final', str(r.data))

    def test_firma_y_sello_digital(self):
        self.informe_final()
        r = self.firmar()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(r.data['sello']), 64)
        self.assertTrue(r.data['sello_valido'])
        self.assertIn('VERIFICACION_FINAL', self.eventos())
        # Leída otra vez de la base (Postgres la regresa en UTC), el sello sigue coincidiendo
        self.assertTrue(VerificacionFinal.objects.get(pk=self.solicitud.pk).sello_valido)
        # Si alguien cambia el contenido después de firmar, el sello ya no coincide
        VerificacionFinal.objects.filter(pk=self.solicitud.pk).update(firmante='Otra persona')
        self.assertFalse(VerificacionFinal.objects.get(pk=self.solicitud.pk).sello_valido)

    def test_resultado_debe_cuadrar_con_los_compromisos(self):
        self.informe_final()
        incumplido = json.dumps([{**COMPROMISOS[0], 'cumplido': False}])
        self.assertIn('sin cumplir', str(self.firmar(compromisos=incumplido).data))
        r = self.firmar(compromisos=incumplido, resultado='NO_CUMPLE')
        self.assertIn('observaciones', r.data)
        self.assertEqual(self.firmar(compromisos=incumplido, resultado='NO_CUMPLE', observaciones='No reforestó').status_code, 200)
        # Una que no cumple se puede repetir con una nueva visita; una que cumple ya no
        r = self.firmar()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn('ya se firmó', str(self.firmar().data))


class CierreTests(BaseCierre):
    """HU-5.1-01 y HU-5.3-01"""

    def test_no_concluye_con_el_expediente_incompleto(self):
        r = self.cerrar()
        self.assertEqual(r.status_code, 400)
        self.assertIn('Verificación técnica final', str(r.data))
        expediente = self.client.get(f'/api/cierres/expediente/?solicitud={self.solicitud.id}').data
        self.assertFalse(all(p['listo'] for p in expediente))

    def test_cierre_por_incumplimiento_pide_motivo(self):
        self.assertIn('observaciones', self.cerrar('NO_CONCLUIDO').data)
        self.assertEqual(self.cerrar('NO_CONCLUIDO', 'Abandonó el proyecto').status_code, 200)
        self.assertIn('ya está cerrado', str(self.cerrar('NO_CONCLUIDO', 'otra vez').data))

    def test_concluye_informe_y_padron(self):
        self.expediente_completo()
        r = self.cerrar()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn('EXPEDIENTE_CERRADO', self.eventos())
        # Cerrado el expediente, la verificación ya no cambia
        self.assertIn('ya está cerrado', str(self.firmar().data))

        fila = next(f for f in self.client.get('/api/cierres/informe/').data if f['programa'] == 'guardabosques')
        self.assertEqual((fila['beneficiarios'], fila['concluidos'], fila['porcentaje_cumplimiento']), (1, 1, 100.0))
        self.assertEqual(fila['monto_pagado'], 25550.0)

        r = self.client.post('/api/cierres/padron/', {'solicitudes': [self.solicitud.id]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIsNotNone(r.data[0]['padron_enviado_el'])
        self.assertIn('PADRON_ENVIADO', self.eventos())

    def test_padron_rechaza_expedientes_no_concluidos(self):
        self.cerrar('NO_CONCLUIDO', 'Incumplió')
        r = self.client.post('/api/cierres/padron/', {'solicitudes': [self.solicitud.id]}, format='json')
        self.assertEqual(r.status_code, 400)


class CertificadoTests(BaseCierre):
    """HU-5.4-01 y HU-5.5-01"""

    def formalizar_certificado(self, **cambios):
        datos = {'solicitud': self.solicitud.id, 'firmantes': 'Director General\nJefa de la Delegación',
                 'firmado_el': self.hoy.isoformat(), 'archivo_firmado': pdf('certificado.pdf'), **cambios}
        return self.client.post('/api/certificados/formalizar/', datos, format='multipart')

    def test_sin_cierre_concluido_no_hay_certificado(self):
        r = self.client.post('/api/certificados/generar/', {'solicitud': self.solicitud.id}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('concluido', str(r.data))

    def test_generar_formalizar_y_enviar(self):
        self.expediente_completo()
        self.cerrar()
        r = self.client.post('/api/certificados/generar/', {'solicitud': self.solicitud.id}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['numero'], f'CG-{self.solicitud.folio_proyecto}')
        self.assertEqual(r.data['estado'], 'GENERADO')

        self.assertIn('Primero formaliza', str(self.client.post('/api/certificados/enviar/', {'solicitud': self.solicitud.id}, format='json').data))
        self.assertIn('firmantes', self.formalizar_certificado(firmantes='  ').data)
        r = self.formalizar_certificado()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['estado'], 'FORMALIZADO')

        mail.outbox.clear()
        r = self.client.post('/api/certificados/enviar/', {'solicitud': self.solicitud.id}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['estado'], 'ENTREGADO')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].attachments[0][0], f'CG-{self.solicitud.folio_proyecto}.pdf')
        self.assertIn('CERTIFICADO_ENTREGADO', self.eventos())
        # Entregado ya no se modifica
        self.assertEqual(self.formalizar_certificado().status_code, 400)

    def test_si_el_correo_falla_no_se_marca_entregado(self):
        self.expediente_completo()
        self.cerrar()
        self.client.post('/api/certificados/generar/', {'solicitud': self.solicitud.id}, format='json')
        self.formalizar_certificado()
        with patch('cierre.views.enviar_certificado', return_value=False):
            r = self.client.post('/api/certificados/enviar/', {'solicitud': self.solicitud.id}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIsNone(Certificado.objects.get(pk=self.solicitud.pk).enviado_el)
        self.assertTrue(Cierre.objects.filter(pk=self.solicitud.pk).exists())
