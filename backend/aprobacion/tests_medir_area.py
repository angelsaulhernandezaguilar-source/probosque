"""HU-2.3-01 · Medir en el mapa un área (por ejemplo, la arbolada) y saber cuántas hectáreas tiene."""
from datetime import timedelta

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.utils import timezone
from rest_framework.test import APITestCase

from registro.models import Convocatoria, Programa, Solicitud


def cuadro(x, y, lado):
    """Cuadrado en grados, con la esquina inferior izquierda en (x, y). Cerca de Amecameca."""
    return [[x, y], [x + lado, y], [x + lado, y + lado], [x, y + lado], [x, y]]


class MedirAreaTests(APITestCase):

    def setUp(self):
        hoy = timezone.localdate()
        convocatoria = Convocatoria.objects.create(
            programa=Programa.objects.get(clave='manejo-forestal'), texto='Prueba',
            fecha_apertura=hoy - timedelta(days=30), fecha_clausura=hoy + timedelta(days=30))
        self.solicitud = Solicitud.objects.create(
            convocatoria=convocatoria, tipo_persona='Núcleo Agrario', nombres='Ejido', primer_apellido='Prueba',
            telefono='7221234567', correo='e@correo.mx', delegacion='Amecameca')
        # Predio de 0.01° x 0.01° (≈ 1.1 km x 1.0 km ≈ 110 ha)
        self.solicitud.poligono = MultiPolygon(Polygon(cuadro(-98.77, 19.12, 0.01)), srid=4326)
        self.solicitud.save()

    def medir(self, anillo):
        return self.client.post('/api/dictamenes/medir-area/', {
            'solicitud': self.solicitud.id, 'area': {'type': 'Polygon', 'coordinates': [anillo]},
        }, format='json')

    def test_area_dentro_del_predio(self):
        r = self.medir(cuadro(-98.77, 19.12, 0.005))  # la cuarta parte del predio
        self.assertEqual(r.status_code, 200, r.data)
        self.assertAlmostEqual(float(r.data['hectareas']), 27.5, delta=1.5)
        self.assertEqual(r.data['hectareas'], r.data['dentro_del_predio'])

    def test_area_que_se_sale_del_predio(self):
        r = self.medir(cuadro(-98.765, 19.12, 0.01))  # la mitad queda fuera
        total, dentro = float(r.data['hectareas']), float(r.data['dentro_del_predio'])
        self.assertAlmostEqual(dentro, total / 2, delta=0.5)

    def test_areas_invalidas(self):
        self.assertIn('3 puntos', str(self.medir([[-98.77, 19.12], [-98.76, 19.12], [-98.77, 19.12]]).data))
        moño = [[-98.77, 19.12], [-98.76, 19.13], [-98.76, 19.12], [-98.77, 19.13], [-98.77, 19.12]]
        self.assertIn('se cruzan', str(self.medir(moño).data))
        self.assertIn('3 puntos', str(self.client.post('/api/dictamenes/medir-area/', {'solicitud': self.solicitud.id, 'area': 'x'}, format='json').data))
