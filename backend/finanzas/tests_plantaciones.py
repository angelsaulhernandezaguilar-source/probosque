"""Plantaciones Sustentables de punta a punta (RO PS 2026). Cada prueba cita la regla que revisa.
Está en finanzas porque es el último módulo de la cadena: usa registro, aprobacion y seguimiento."""
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError

from registro.apoyos import ajuste_ps, calcular_apoyo_ps, plantas_ps
from registro.models import Solicitud
from registro.plazos import ultimo_dia_habil_de_septiembre
from seguimiento.models import Reporte
from seguimiento.tests import pdf

from .models import Ministracion
from .tests import BaseFinanzas


class ApoyosPlantacionesTests(BaseFinanzas):
    """RO PS 7.2 · Conceptos de apoyo, montos y planta por hectárea (HU-1.2-01, HU-2.5-01 y HU-3.3-01)."""
    programa = 'plantaciones'

    def nueva(self, **datos):
        return Solicitud(
            convocatoria=self.solicitud.convocatoria, tipo_persona='Propietario', nombres='Otra', primer_apellido='Persona',
            telefono='7220000000', correo='otra@correo.mx', delegacion='Toluca', datos_programa=datos,
        )

    def test_monto_por_concepto(self):
        self.assertEqual(calcular_apoyo_ps({'concepto': 'plantacion', 'superficie': 20})['total'], 200_000)   # $10,000/ha
        mantenimiento = calcular_apoyo_ps({'concepto': 'mantenimiento', 'superficie': '0.5'})                 # $5,000/ha
        self.assertEqual((mantenimiento['total'], mantenimiento['primera'], mantenimiento['segunda']), (2500, 1750, 750))
        self.assertEqual(calcular_apoyo_ps({'concepto': 'navideno', 'superficie': 3})['total'], 0)            # sin recurso

    def test_superficie_minima_y_maxima_por_concepto(self):
        for datos, mensaje in [
            ({'concepto': 'plantacion', 'superficie': '0.9'}, 'mínima del concepto I es de 1 ha'),
            ({'concepto': 'plantacion', 'superficie': 151}, 'máxima del concepto I es de 150 ha'),
            ({'concepto': 'mantenimiento', 'superficie': '0.4'}, 'mínima del concepto II es de 0.5 ha'),
            ({'concepto': 'navideno', 'superficie': '0.4'}, 'mínima del concepto III es de 0.5 ha'),
            ({'superficie': 10}, 'Elige el concepto de apoyo'),
            ({'concepto': 'plantacion', 'superficie': 2, 'plantacionMaderable': 2, 'plantacionAgave': 1}, 'no pueden sumar más'),
        ]:
            with self.assertRaisesMessage(ValidationError, mensaje):
                self.nueva(**datos).full_clean()
        self.nueva(concepto='navideno', superficie=400).full_clean()  # el concepto III no tiene máximo

    def test_la_api_regresa_el_apoyo_y_la_planta(self):
        self.solicitud.datos_programa = {'concepto': 'plantacion', 'superficie': 3, 'plantacionMaderable': 2, 'plantacionNavidena': 1}
        self.solicitud.save(update_fields=['datos_programa'])
        datos = self.client.get(f'/api/solicitudes/{self.solicitud.id}/').data
        self.assertEqual(datos['apoyo']['total'], 30_000)
        # 2 ha maderables × 1,100 + 1 ha navideña × 2,000 a 2,500
        self.assertEqual((datos['planta']['minimo'], datos['planta']['maximo']), (4_200, 4_700))

    def test_planta_de_mantenimiento_es_solo_reposicion(self):
        self.assertEqual(plantas_ps({'concepto': 'mantenimiento', 'superficie': 2})['maximo'], 2_500)  # 1,250 por ha
        self.assertEqual(plantas_ps({'concepto': 'navideno', 'superficie': 1})['maximo'], 1_250)
        self.assertEqual(plantas_ps({'concepto': 'plantacion', 'superficie': 1})['maximo'], 2_500)     # sin desglose de tipos

    def test_el_comite_no_aprueba_un_monto_distinto_al_de_las_reglas(self):
        self.solicitud.datos_programa = {'concepto': 'plantacion', 'superficie': 2}
        self.solicitud.estado = Solicitud.Estado.JURIDICO_FAVORABLE
        self.solicitud.save(update_fields=['datos_programa', 'estado'])
        with self.assertRaisesMessage(ValidationError, 'el monto debe ser $20,000.00'):
            self.solicitud.aprobar_por_comite('PS-2026-P009', Decimal('25000'))
        self.solicitud.aprobar_por_comite('PS-2026-P009', Decimal('20000'))
        self.assertEqual(self.solicitud.estado, Solicitud.Estado.BENEFICIARIO)

    def test_el_vale_no_ampara_mas_planta_que_la_tabla(self):
        self.solicitud.datos_programa = {'concepto': 'plantacion', 'superficie': 2, 'plantacionMaderable': 2}
        self.solicitud.save(update_fields=['datos_programa'])
        vale = {'solicitud': self.solicitud.id, 'vivero': 'Vivero Santa Cruz', 'especies': 'Pinus greggii'}
        r = self.client.post('/api/vales-planta/', {**vale, 'cantidad': 2_201}, format='multipart')
        self.assertEqual(r.status_code, 400)
        self.assertIn('máximo 2,200 plantas', str(r.data))
        r = self.client.post('/api/vales-planta/', {**vale, 'cantidad': 2_000}, format='multipart')
        self.assertEqual(r.status_code, 201, r.data)
        # Entregado el primero, el segundo solo puede amparar las 200 que faltan
        self.client.post(f'/api/vales-planta/{r.data["id"]}/entregar/', {'entregado_el': self.hoy.isoformat()}, format='multipart')
        r = self.client.post('/api/vales-planta/', {**vale, 'cantidad': 201}, format='multipart')
        self.assertIn('puede amparar hasta 200', str(r.data))
        self.assertEqual(self.client.post('/api/vales-planta/', {**vale, 'cantidad': 200}, format='multipart').status_code, 201)

    def test_las_actividades_concluyen_el_ultimo_dia_habil_de_septiembre(self):
        formalizacion = self.solicitud.formalizacion
        tope = ultimo_dia_habil_de_septiembre(formalizacion.firmado_el)
        self.assertEqual((tope.month, tope.weekday() < 5), (9, True))
        self.solicitud.anotar('Contrato enviado.', evento='CONTRATO_ENVIADO')
        formalizacion.fecha_limite_obligaciones = tope + timedelta(days=1)
        with self.assertRaisesMessage(ValidationError, 'último día hábil de septiembre'):
            formalizacion.clean()
        formalizacion.fecha_limite_obligaciones = tope
        try:
            formalizacion.clean()
        except ValidationError as error:  # la firma de la base es anterior al envío; aquí solo importa la fecha límite
            self.assertNotIn('fecha_limite_obligaciones', error.message_dict)


class VerificacionYSegundaMinistracionTests(BaseFinanzas):
    """RO PS 7.2 (criterios generales 9 y 10) y 8.1.9 c) · Verificación final en campo y segunda ministración
    proporcional (HU-3.2-01 y HU-4.1-02)."""
    programa = 'plantaciones'

    def setUp(self):
        super().setUp()
        # 2 ha del concepto I: $20,000 → 70% $14,000 y 30% $6,000
        self.solicitud.datos_programa = {'concepto': 'plantacion', 'superficie': 2, 'plantacionMaderable': 2}
        self.solicitud.monto_aprobado = Decimal('20000')
        self.solicitud.save(update_fields=['datos_programa', 'monto_aprobado'])
        self.primera, self.segunda = [m['id'] for m in self.asignar('70-30').data]
        self.assertEqual(self.preparar(self.primera).status_code, 200)
        self.assertEqual(self.pagar(self.primera).status_code, 200)
        Reporte.objects.create(solicitud=self.solicitud, tipo='FINAL', actividades='Plantación concluida.', archivo=pdf())

    def verificar(self, **cambios):
        datos = {
            'solicitud': self.solicitud.id, 'modalidad': 'CAMPO', 'obligacion': 'FINAL', 'fecha': self.hoy.isoformat(),
            'resultado': 'CUMPLE', 'formato': pdf('FO-PB-509-A.pdf'), 'porcentaje_ejecutado': '100', 'planta_distribuida': 'true',
            **cambios,
        }
        return self.client.post('/api/inspecciones/', {k: v for k, v in datos.items() if v is not None}, format='multipart')

    def test_la_verificacion_pide_porcentaje_y_distribucion(self):
        r = self.verificar(porcentaje_ejecutado=None, planta_distribuida=None)
        self.assertEqual(r.status_code, 400)
        self.assertIn('porcentaje_ejecutado', r.data)
        self.assertIn('planta_distribuida', r.data)
        self.assertIn('en campo', str(self.verificar(modalidad='GABINETE').data))
        self.assertIn('va de 0 a 100', str(self.verificar(porcentaje_ejecutado='120').data))

    def test_menos_de_70_o_planta_concentrada_no_puede_cumplir(self):
        self.assertIn('procede el reintegro', str(self.verificar(porcentaje_ejecutado='69.5').data))
        self.assertIn('se concentró en una fracción', str(self.verificar(planta_distribuida='false').data))

    def test_al_100_se_paga_el_30_completo(self):
        self.assertEqual(self.verificar().status_code, 201)
        self.assertEqual(self.preparar(self.segunda).status_code, 200)
        self.assertEqual(Ministracion.objects.get(pk=self.segunda).monto, Decimal('6000.00'))

    def test_entre_70_y_99_se_paga_la_parte_proporcional(self):
        self.assertEqual(self.verificar(porcentaje_ejecutado='85').status_code, 201)
        r = self.preparar(self.segunda)
        self.assertEqual(r.status_code, 200, r.data)
        # Apoyo final: 85% de $20,000 = $17,000; ya se pagaron $14,000 → la segunda es de $3,000
        self.assertEqual(r.data['monto'], '3000.00')
        self.solicitud.refresh_from_db()
        self.assertIn('se ajustó de $6,000.00 a $3,000.00', self.solicitud.historial[-1]['nota'])
        self.assertEqual(self.pagar(self.segunda).status_code, 200)  # Finanzas paga el monto ajustado

    def test_con_70_exacto_no_hay_segunda_ministracion(self):
        self.assertEqual(ajuste_ps(20_000, 70), Decimal('14000.00'))
        self.assertEqual(self.verificar(porcentaje_ejecutado='70').status_code, 201)
        r = self.preparar(self.segunda)
        self.assertEqual(r.status_code, 400)
        self.assertIn('no hay segunda ministración que tramitar', str(r.data))

    def test_menos_de_70_bloquea_el_pago_y_manda_a_reintegro(self):
        r = self.verificar(resultado='NO_CUMPLE', porcentaje_ejecutado='55', observaciones='Solo se plantó la mitad del predio.')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.preparar(self.segunda)
        self.assertEqual(r.status_code, 400)
        self.assertIn('se ejecutó el 55% de la superficie', str(r.data))
        self.assertIn('reintegro', str(r.data))

    def test_sin_verificacion_no_se_turna_la_segunda(self):
        self.assertIn('Falta la verificación final en campo', str(self.preparar(self.segunda).data))


class MantenimientoNavidenoTests(BaseFinanzas):
    """RO PS 7.2, concepto III: sin recurso económico; el apoyo es la planta."""
    programa = 'plantaciones'

    def test_no_se_asignan_ministraciones(self):
        self.solicitud.datos_programa = {'concepto': 'navideno', 'superficie': 1}
        self.solicitud.monto_aprobado = Decimal('0')
        self.solicitud.save(update_fields=['datos_programa', 'monto_aprobado'])
        r = self.asignar('70-30')
        self.assertEqual(r.status_code, 400)
        self.assertIn('no recibe recurso económico', str(r.data))


class EscenarioPlantacionesTests(BaseFinanzas):
    """El comando escenario_plantaciones recorre el trámite completo por la API (lo que se le enseña al profesor)."""
    programa = 'plantaciones'

    def correr(self, ejecutado):
        from io import StringIO

        from django.core.management import call_command
        salida = StringIO()
        call_command('escenario_plantaciones', ejecutado=Decimal(ejecutado), stdout=salida)
        self.assertIn('terminado: sí', salida.getvalue(), salida.getvalue())
        solicitud = Solicitud.objects.get(folio_proyecto__endswith='-E')
        return solicitud, sum(m.importe for m in solicitud.ministraciones.filter(estado='PAGADA')), salida.getvalue()

    def test_con_85_por_ciento_se_paga_la_parte_proporcional(self):
        solicitud, pagado, salida = self.correr(85)
        self.assertEqual((solicitud.monto_aprobado, pagado), (Decimal('30000'), Decimal('25500')))  # RO PS 7.2
        self.assertEqual(salida.count('Regla comprobada'), 4)  # monto, septiembre, tope de planta y verificación

    def test_con_100_por_ciento_se_paga_completo(self):
        solicitud, pagado, _ = self.correr(100)
        self.assertEqual(pagado, solicitud.monto_aprobado)

    def test_con_menos_de_70_no_hay_segunda_ministracion(self):
        solicitud, pagado, salida = self.correr(55)
        self.assertEqual(pagado, Decimal('21000'))  # solo la primera; RO PS 8.1.9 c: procede el reintegro
        self.assertIn('Corresponde el reintegro', salida)
