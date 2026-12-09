"""HU-2.5-01 · Criterios de priorización del listado (RO 8.1.2)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from registro.models import Convocatoria, Programa, Solicitud

from .models import Listado

TODO_NO_PEG = {c: 'NO' for c in 'abcdefghi'}


class PriorizacionTests(APITestCase):

    def convocatoria(self, programa):
        hoy = timezone.localdate()
        return Convocatoria.objects.create(programa=Programa.objects.get(clave=programa), texto='Prueba',
                                           fecha_apertura=hoy - timedelta(days=30), fecha_clausura=hoy + timedelta(days=30))

    def factible(self, convocatoria, nombre, registro, datos=None):
        s = Solicitud.objects.create(convocatoria=convocatoria, tipo_persona='Núcleo Agrario', nombres=nombre,
                                     primer_apellido='Prueba', telefono='7221234567', correo=f'{nombre}@correo.mx',
                                     delegacion='Toluca', datos_programa=datos or {})
        Solicitud.objects.filter(pk=s.pk).update(estado=Solicitud.Estado.JURIDICO_FAVORABLE, fecha_registro=registro)
        s.refresh_from_db()
        return s

    def evaluar(self, solicitud, respuestas):
        return self.client.post('/api/priorizaciones/evaluar/', {'solicitud': solicitud.id, 'respuestas': respuestas}, format='json')

    def prioridad(self, solicitud):
        return self.client.get(f'/api/solicitudes/{solicitud.id}/').data['prioridad']

    def test_guardabosques_suma_los_puntos_de_la_ro(self):
        s = self.factible(self.convocatoria('guardabosques'), 'Ejido', timezone.localdate(),
                          {'gruposPrioritarios': ['Mujeres o grupo de mujeres']})
        detalle = self.client.get(f'/api/priorizaciones/criterios/?solicitud={s.id}').data
        self.assertEqual(detalle['regla'], 'CRITERIOS')
        self.assertEqual(detalle['maximo'], 42)  # 5+5+5+5+4+5+5+5+3 (RO PEG 8.1.2 a-i)
        self.assertEqual(detalle['sugeridas'], {'g': 'SI'})  # el formulario dice que participan mujeres
        self.assertEqual(self.prioridad(s), {'regla': 'CRITERIOS', 'puntaje': None})

        r = self.evaluar(s, {**TODO_NO_PEG, 'a': 'SI', 'e': 'SI', 'i': 'SI'})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['puntaje'], 12.0)  # 5 + 4 + 3
        self.assertEqual(self.prioridad(s)['puntaje'], 12.0)

    def test_faltan_criterios_o_valores_invalidos(self):
        s = self.factible(self.convocatoria('guardabosques'), 'Ejido', timezone.localdate())
        self.assertIn('Faltan', str(self.evaluar(s, {'a': 'SI'}).data))
        self.assertIn('Faltan', str(self.evaluar(s, {**TODO_NO_PEG, 'a': 'TAL VEZ'}).data))

    def test_psah_usa_el_cuadro_de_100_puntos(self):
        s = self.factible(self.convocatoria('servicios-ambientales'), 'Predio', timezone.localdate())
        mejor = {'1': 'TEMPLADO', '2': 'NO', '3': 'NO', '4': 'NO', '5': 'NO', '6': 'PERMANENTES', '7': 'SI',
                 '8': 'FEDERAL', '9': 'ALTO', '12': 'ALTA', '13': 'DEFICIT', '14': 'SI'}
        self.assertEqual(self.evaluar(s, mejor).data['puntaje'], 100.0)

    def test_mfs_y_restauracion_no_se_capturan(self):
        mfs = self.factible(self.convocatoria('manejo-forestal'), 'MFS', timezone.localdate())
        rhf = self.factible(self.convocatoria('restauracion'), 'RHF', timezone.localdate())
        self.assertEqual(self.prioridad(mfs)['regla'], 'DICTAMEN_TECNICO')
        self.assertEqual(self.prioridad(rhf), {'regla': 'FECHA', 'puntaje': None})
        self.assertIn('dictamen técnico', str(self.evaluar(mfs, {}).data))
        self.assertIn('fecha', str(self.evaluar(rhf, {}).data))

    def test_no_se_cambia_con_el_listado_aprobado_ni_fuera_del_preliminar(self):
        convocatoria = self.convocatoria('guardabosques')
        s = self.factible(convocatoria, 'Ejido', timezone.localdate())
        Listado.objects.create(convocatoria=convocatoria, techo=100000, aprobado_el=timezone.localdate())
        self.assertIn('ya está aprobado', str(self.evaluar(s, TODO_NO_PEG).data))
        Solicitud.objects.filter(pk=s.pk).update(estado=Solicitud.Estado.EN_DICTAMEN)
        self.assertIn('factibles', str(self.evaluar(s, TODO_NO_PEG).data))
