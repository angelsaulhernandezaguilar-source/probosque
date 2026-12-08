# Pruebas de la cola de atención del Comité, el cierre del expediente (HU-5.1-01), el padrón (HU-5.3-01),
# la lista oficial pública (HU-2.6-01) y el escenario completo, todo con Restauración Hidrológico-Forestal.
# Correr con: docker compose exec backend python manage.py test cierre
from io import StringIO

from django.core.management import call_command
from django.utils import timezone

from registro.models import Solicitud

from .models import CORREOS_COMITE, CierreExpediente, RevisionComite, motivo_sin_cierre, repartir_cola
from .tests import BaseRestauracion


class ColaComiteTests(BaseRestauracion):
    """Cada expediente con dictamen jurídico favorable se asigna a un integrante, parejo y en orden de llegada."""

    def nueva(self, n):
        s = self.nueva_solicitud({'superficieTotal': 6, 'bosquesAgua': 6}, correo=f'cola{n}@correo.mx')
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
        self.llevar_a_factible()
        self.client.get('/api/comite/cola/')  # se asigna
        monto = str(self.solicitud.apoyo['total'])
        r = self.client.post('/api/listados/aprobar/', {
            'convocatoria': self.convocatoria.pk, 'techo': monto, 'comprometido': monto, 'disponible': '0',
            'filas': [], 'aprobadas': [{'solicitud': self.solicitud.pk, 'folio_proyecto': 'RHF-2026-P001', 'monto': monto}],
        }, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('Faltan revisiones del Comité', str(r.data))


class CierreYEscenarioTests(BaseRestauracion):
    """HU-5.1-01, 5.3-01 y 2.6-01 sobre un expediente de Restauración que recorrió todo el trámite."""

    def escenario(self):
        salida = StringIO()
        call_command('escenario_completo', stdout=salida)
        self.assertIn('cerrado: sí', salida.getvalue(), salida.getvalue())
        return CierreExpediente.objects.get().solicitud

    def test_no_se_cierra_sin_contrato_ni_verificacion(self):
        Solicitud.objects.filter(pk=self.solicitud.pk).update(estado=Solicitud.Estado.BENEFICIARIO)
        self.solicitud.refresh_from_db()
        self.assertIn('formaliza', motivo_sin_cierre(self.solicitud))
        r = self.client.post('/api/cierres/cerrar/', {'solicitud': self.solicitud.pk, 'acuerdo': 'CAS/RHF/01/2026'})
        self.assertEqual(r.status_code, 400)

    def test_escenario_completo_cierra_exporta_y_publica_sin_datos_personales(self):
        s = self.escenario()
        cierre = s.cierre
        self.assertEqual(cierre.informe['total_pagado'], cierre.informe['monto_aprobado'])  # se pagó todo
        # HU-5.3-01: el padrón solo lleva a quienes concluyeron
        padron = self.client.get('/api/cierres/padron/').content.decode('utf-8-sig')
        self.assertIn(s.folio_proyecto, padron)
        self.assertEqual(self.client.get('/api/cierres/pendientes/').data, [])
        stats = {e['clave']: e for e in self.client.get('/api/cierres/estadisticas/').data}
        self.assertEqual(stats['restauracion']['cerrados'], 1)
        # HU-2.6-01: la lista pública no trae datos personales
        fila = next(f for f in self.client.get('/api/publico/resultados/').data if f['folio_proyecto'] == s.folio_proyecto)
        for privado in ('nombre', 'nombres', 'correo', 'telefono', 'curp', 'clabe'):
            self.assertNotIn(privado, fila)
