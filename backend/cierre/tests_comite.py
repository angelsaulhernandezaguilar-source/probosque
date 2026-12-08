# Pruebas de la cola de atención del Comité, el cierre del expediente (HU-5.1-01), el padrón (HU-5.3-01)
# y la lista oficial pública (HU-2.6-01).
# Correr con: docker compose exec backend python manage.py test cierre
from django.utils import timezone

from finanzas.tests import BaseFinanzas
from registro.models import Solicitud
from seguimiento.models import Inspeccion
from seguimiento.tests import pdf

from .models import CORREOS_COMITE, CierreExpediente, RevisionComite, repartir_cola


class ColaComiteTests(BaseFinanzas):
    """Cada expediente con dictamen jurídico favorable se asigna a un integrante, parejo y en orden de llegada."""

    def nueva(self, n):
        s = Solicitud.objects.create(
            convocatoria=self.solicitud.convocatoria, tipo_persona='Núcleo Agrario', nombres=f'Ejido {n}',
            primer_apellido='Cola', telefono='7221234567', correo=f'cola{n}@correo.mx', delegacion='Toluca',
        )
        Solicitud.objects.filter(pk=s.pk).update(estado=Solicitud.Estado.JURIDICO_FAVORABLE)
        return s

    def test_reparte_parejo_y_no_reasigna(self):
        for n in range(6):
            self.nueva(n)
        self.assertEqual(repartir_cola(), 6)
        cargas = [RevisionComite.objects.filter(miembro=c).count() for c in CORREOS_COMITE]
        self.assertEqual(sorted(cargas), [1, 1, 2, 2])  # 6 entre 4: nadie lleva más de uno de diferencia
        self.assertEqual(repartir_cola(), 0)  # lo ya asignado no se vuelve a repartir
        # Aunque alguien ya votó todo lo suyo, el siguiente va a quien lleva menos en total
        RevisionComite.objects.filter(miembro=CORREOS_COMITE[0]).update(voto='A_FAVOR', revisada_el=timezone.now())
        self.nueva(7)
        repartir_cola()
        cargas = [RevisionComite.objects.filter(miembro=c).count() for c in CORREOS_COMITE]
        self.assertEqual(sorted(cargas), [1, 2, 2, 2])

    def test_votar_en_contra_pide_motivo_y_queda_en_historial(self):
        s = self.nueva(1)
        fila = self.client.get('/api/comite/cola/').data[0]
        r = self.client.post(f'/api/comite/cola/{fila["id"]}/revisar/', {'voto': 'EN_CONTRA'}, format='json')
        self.assertIn('comentario', r.data)
        r = self.client.post(f'/api/comite/cola/{fila["id"]}/revisar/',
                             {'voto': 'A_FAVOR', 'comentario': 'Cumple.'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        s.refresh_from_db()
        self.assertEqual(s.historial[-1]['evento'], 'REVISION_COMITE')

    def test_no_se_aprueba_el_listado_con_revisiones_pendientes(self):
        s = self.nueva(1)
        self.client.get('/api/comite/cola/')  # se asigna
        r = self.client.post('/api/listados/aprobar/', {
            'convocatoria': s.convocatoria_id, 'techo': '100000', 'comprometido': '25550', 'disponible': '74450',
            'filas': [], 'aprobadas': [{'solicitud': s.pk, 'folio_proyecto': 'PEG-2026-P001', 'monto': '25550'}],
        }, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('Faltan revisiones del Comité', str(r.data))


class CierreTests(BaseFinanzas):
    """HU-5.1-01: el expediente se cierra solo cuando se cumplió y se pagó todo."""

    def pagar_todo(self):
        self.reporte_mensual()
        self.asignar('PEG-1')
        m = self.solicitud.ministraciones.get()
        self.assertEqual(self.preparar(m.pk).status_code, 200)
        self.assertEqual(self.pagar(m.pk).status_code, 200)

    def inspeccion_final(self):
        Inspeccion.objects.create(
            solicitud=self.solicitud, modalidad='CAMPO', obligacion='FINAL', fecha=self.hoy, resultado='CUMPLE',
            formato=pdf('fo-pb-509-a.pdf'),
        )

    def test_cierra_dice_que_falta_y_exporta_al_padron(self):
        r = self.client.post('/api/cierres/cerrar/', {'solicitud': self.solicitud.pk, 'acuerdo': 'CASPEG/01/2026'})
        self.assertIn('inspección de obligaciones finales', str(r.data))
        self.inspeccion_final()
        r = self.client.post('/api/cierres/cerrar/', {'solicitud': self.solicitud.pk, 'acuerdo': 'CASPEG/01/2026'})
        self.assertIn('ministraciones', str(r.data))
        self.pagar_todo()
        r = self.client.post('/api/cierres/cerrar/', {'solicitud': self.solicitud.pk, 'acuerdo': 'CASPEG/01/2026'})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['informe']['total_pagado'], 25550.0)
        self.assertEqual(CierreExpediente.objects.count(), 1)
        padron = self.client.get('/api/cierres/padron/').content.decode('utf-8-sig')
        self.assertIn(self.solicitud.folio_proyecto, padron)
        self.assertEqual(self.client.get('/api/cierres/pendientes/').data, [])
        stats = {e['clave']: e for e in self.client.get('/api/cierres/estadisticas/').data}
        self.assertEqual(stats['guardabosques']['cerrados'], 1)
        self.assertEqual(stats['guardabosques']['monto_pagado'], 25550.0)

    def test_lista_publica_sin_datos_personales(self):
        fila = self.client.get('/api/publico/resultados/').data[0]
        self.assertEqual(fila['folio_proyecto'], self.solicitud.folio_proyecto)
        for privado in ('nombre', 'nombres', 'correo', 'telefono', 'curp', 'clabe'):
            self.assertNotIn(privado, fila)


class EscenarioCompletoTests(BaseFinanzas):
    """El comando escenario_completo recorre todo el trámite por la API y termina con el expediente cerrado."""

    def test_guardabosques_y_restauracion_de_principio_a_fin(self):
        from io import StringIO

        from django.core.management import call_command
        for programa in ('guardabosques', 'restauracion'):
            salida = StringIO()
            call_command('escenario_completo', programa=programa, stdout=salida)
            self.assertIn('cerrado: sí', salida.getvalue(), salida.getvalue())
