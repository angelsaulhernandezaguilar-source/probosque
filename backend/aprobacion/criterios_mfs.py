"""HU-2.3-01 · Dictamen técnico de Manejo Forestal Sustentable (RO MFS 2026, numeral 8.1.1.3 inciso a).

El área técnica revisa el polígono del predio y califica la solicitud con la tabla de criterios
que corresponde a lo que pidió: cada criterio se contesta Sí o No y cada respuesta vale ciertos puntos.
Con todo "Sí" se llega a 100 y con todo "No" a 50. Ese puntaje ordena después el listado del Comité
cuando el presupuesto no alcanza para todas (RO 8.1.1.3: "desde el puntaje más alto ... en caso de
empate ... la fecha en que fue registrada").

Este archivo solo tiene DATOS y cuentas sencillas; el modelo Dictamen (models.py) los usa.
"""
from decimal import Decimal

from registro.apoyos import (
    FSC_CUSTODIA, FSC_MANEJO, FSC_MANT_CUSTODIA, FSC_MANT_MANEJO, FSC_SERVICIOS, MADERABLE, PMF_COMBINADO,
)

# Cada criterio: (número en la RO, texto, puntos si es Sí, puntos si es No)
TABLAS = {
    'ETF': {
        'titulo': 'A) Estudios Técnicos Forestales',
        'criterios': [
            (1, 'Predio(s) con mayor superficie forestal para su tipo de estudio (rango alto: PMF 51-95, 151-250 '
                'o más de 501 ha; DTU más de 251 ha; no maderable y UMA más de 501 ha; informe preventivo 151-250 ha)', 10, 5),
            (2, 'Solicita las dos modalidades en un mismo estudio (maderable y no maderable)', 5, 5),
            (3, 'Cuenta con alguna certificación en manejo forestal', 5, 2),
            (4, 'Solicita aprovechamiento por primera vez', 5, 2),
            (5, 'Se encuentra en zona de alto potencial para su aprovechamiento', 5, 3),
            (6, 'Se encuentra en Área Natural Protegida federal o estatal', 8, 3),
            (7, 'No tiene sobreposición con otros predios apoyados', 4, 3),
            (8, 'No se encuentra sancionado por PROFEPA', 5, 3),
            (9, 'Se encuentra en comunidad indígena', 5, 3),
            (10, 'No presenta problemas internos', 5, 3),
            (11, 'Cuenta con infraestructura caminera', 5, 3),
            (12, 'La persona titular o representante legal es mujer', 6, 3),
            (13, 'Forma parte de una organización o asociación de silvicultores', 8, 4),
            (14, 'La persona titular o representante legal tiene enfermedades crónico degenerativas', 6, 2),
            (15, 'La persona titular o representante legal es víctima u ofendida del delito', 6, 2),
            (16, 'La persona titular o representante legal es repatriada', 6, 2),
            (17, 'La titular o representante legal es mujer cuidadora de hijas e hijos menores de edad, '
                 'de mujeres privadas de su libertad por resolución judicial', 6, 2),
        ],
    },
    'FSC_MANEJO': {
        'titulo': 'B) Certificación FSC · Manejo forestal (requiere programa de manejo autorizado)',
        'criterios': [
            (1, 'Está dentro de una organización, UMAFOR o unión de ejidos para incorporarse a la certificación', 10, 5),
            (2, 'Cuenta con apoyos del Pago por Servicios Ambientales Hidrológicos del Estado de México', 10, 5),
            (3, 'Está en un ANP donde se permite el aprovechamiento maderable', 10, 5),
            (4, 'No ha sido sancionado por PROFEPA en los últimos 3 años', 10, 5),
            (5, 'Tiene documentación de aprovechamiento de los últimos 5 años (remisiones, informes anuales, '
                'sanidad, liberación de áreas de corta)', 10, 5),
            (6, 'Tiene documentación de los últimos 5 años (declaraciones de Hacienda, predial, actas de asamblea)', 10, 5),
            (7, 'La persona titular o representante legal es mujer', 10, 5),
            (8, 'La persona titular o representante legal tiene enfermedades crónico degenerativas', 8, 4),
            (9, 'La persona titular o representante legal es víctima u ofendida del delito', 8, 4),
            (10, 'La persona titular o representante legal es repatriada', 7, 4),
            (11, 'La titular o representante legal es mujer cuidadora de hijas e hijos menores de edad, '
                 'de mujeres privadas de su libertad por resolución judicial', 7, 3),
        ],
    },
    # En el PDF de la RO no se leen los puntos de los criterios 10 y 17 de esta tabla. Se dedujeron
    # para que sume 100 / 50 como las demás (por definir con el área técnica).
    'FSC_CUSTODIA': {
        'titulo': 'B) Certificación FSC · Cadena de custodia (centro de almacenamiento o transformación)',
        'criterios': [
            (1, 'El centro de transformación corresponde a una empresa social', 7, 3),
            (2, 'Cuenta con estufa de secado', 6, 3),
            (3, 'Está constituido en una empresa social de varios núcleos agrarios', 6, 3),
            (4, 'El centro de transformación y almacenamiento está legalmente establecido', 6, 3),
            (5, 'No tiene sanciones de PROFEPA en los últimos 3 años', 6, 3),
            (6, 'Actualmente se encuentra operando', 7, 3),
            (7, 'Factura todos los productos derivados de la madera', 5, 3),
            (8, 'Tiene su propio proceso administrativo', 5, 3),
            (9, 'Acredita el abastecimiento de materia prima de aprovechamiento maderable', 5, 3),
            (10, 'Cuenta con la opinión de cumplimiento de obligaciones fiscales vigente', 10, 5),
            (11, 'Se encuentra en comunidad indígena', 7, 3),
            (12, 'Tiene documentación de los últimos 5 años (Hacienda, actas, entradas y salidas)', 5, 3),
            (13, 'La persona titular o representante legal es mujer', 5, 3),
            (14, 'La persona titular o representante legal tiene enfermedades crónico degenerativas', 5, 2),
            (15, 'La persona titular o representante legal es víctima u ofendida del delito', 5, 3),
            (16, 'La persona titular o representante legal es repatriada', 5, 2),
            (17, 'La titular o representante legal es mujer cuidadora de hijas e hijos menores de edad, '
                 'de mujeres privadas de su libertad por resolución judicial', 5, 2),
        ],
    },
    'FSC_MANT_MANEJO': {
        'titulo': 'B) Certificación FSC · Mantenimiento de la certificación de manejo forestal',
        'criterios': [
            (1, 'El certificado de los predios participantes es de forma grupal FSC', 70, 30),
            (2, 'El certificado está vigente', 30, 20),
        ],
    },
    'FSC_MANT_CUSTODIA': {
        'titulo': 'B) Certificación FSC · Mantenimiento de la certificación de cadena de custodia',
        'criterios': [
            (1, 'Núcleo agrario con certificado FSC', 70, 30),
            (2, 'El certificado está vigente', 30, 20),
        ],
    },
    'FSC_SERVICIOS': {
        'titulo': 'B) Certificación FSC · Declaración de servicios ecosistémicos',
        'criterios': [
            (1, 'El certificado de los predios participantes es de forma grupal FSC', 70, 30),
            (2, 'El certificado está vigente', 30, 20),
        ],
    },
}

# Qué tabla se usa para cada certificación que se puede marcar en el formulario FO-PB-501B
TABLA_DE_CERTIFICACION = {
    FSC_MANEJO: 'FSC_MANEJO',
    FSC_CUSTODIA: 'FSC_CUSTODIA',
    FSC_MANT_MANEJO: 'FSC_MANT_MANEJO',
    FSC_MANT_CUSTODIA: 'FSC_MANT_CUSTODIA',
    FSC_SERVICIOS: 'FSC_SERVICIOS',
}

# Criterio que el sistema contesta solo con PostGIS: "no tiene sobreposición" (tabla A, criterio 7)
CRITERIO_SOBREPOSICION = ('ETF', 7)

# Grupos prioritarios que la persona marcó en el formulario → criterio que se sugiere en "Sí".
# Solo son sugerencias: el área técnica confirma con los documentos.
SUGERENCIAS_POR_GRUPO = {
    'Con enfermedades crónico degenerativas': {'ETF': 14, 'FSC_MANEJO': 8, 'FSC_CUSTODIA': 14},
    'Víctimas u ofendidas del delito': {'ETF': 15, 'FSC_MANEJO': 9, 'FSC_CUSTODIA': 15},
    'Repatriadas': {'ETF': 16, 'FSC_MANEJO': 10, 'FSC_CUSTODIA': 16},
    'Mujeres cuidadoras de hijas e hijos menores de edad': {'ETF': 17, 'FSC_MANEJO': 11, 'FSC_CUSTODIA': 17},
}

# RO 7.2: el Programa de Manejo Forestal (maderable o combinado) solo se apoya en más de 7 hectáreas
SUPERFICIE_MINIMA_PMF = Decimal('7')


def _lista(datos, campo):
    valor = datos.get(campo) or []
    return valor if isinstance(valor, list) else [valor]


def tablas_de(datos):
    """Claves de las tablas que aplican según lo que pidió: ['ETF', 'FSC_MANEJO']..."""
    tablas = ['ETF'] if _lista(datos, 'estudiosTecnicos') else []
    for certificacion in _lista(datos, 'certificacionesFsc'):
        clave = TABLA_DE_CERTIFICACION.get(certificacion)
        if clave and clave not in tablas:
            tablas.append(clave)
    return tablas


def pide_estudio_tecnico(datos):
    """Los Estudios Técnicos Forestales llevan polígono y superficie arbolada; las certificaciones no."""
    return bool(_lista(datos, 'estudiosTecnicos'))


def superficie_minima(datos):
    """Hectáreas arboladas mínimas para que el dictamen pueda ser favorable (None si no hay mínimo)."""
    estudios = _lista(datos, 'estudiosTecnicos')
    return SUPERFICIE_MINIMA_PMF if (MADERABLE in estudios or PMF_COMBINADO in estudios) else None


def sugerencias(datos):
    """{'ETF': {14: True}, ...}: criterios que el formulario ya permite suponer en "Sí"."""
    resultado = {}
    for grupo in _lista(datos, 'gruposPrioritarios'):
        for tabla, numero in SUGERENCIAS_POR_GRUPO.get(grupo, {}).items():
            resultado.setdefault(tabla, {})[numero] = True
    return resultado


def faltantes(tablas, evaluacion):
    """Criterios sin contestar, como texto: ['A) Estudios Técnicos Forestales: 3, 5']."""
    pendientes = []
    for clave in tablas:
        respuestas = evaluacion.get(clave) or {}
        sin_respuesta = [str(n) for n, *_ in TABLAS[clave]['criterios'] if not isinstance(respuestas.get(str(n)), bool)]
        if sin_respuesta:
            pendientes.append(f'{TABLAS[clave]["titulo"]}: {", ".join(sin_respuesta)}')
    return pendientes


def puntaje(tablas, evaluacion):
    """Puntos de cada tabla (de 50 a 100) y el promedio, que es el puntaje del dictamen.
    Se promedia para que pedir dos conceptos no dé más de 100 puntos (criterio propio: la RO no dice
    cómo combinar dos tablas; por definir con el área técnica)."""
    por_tabla = {}
    for clave in tablas:
        respuestas = evaluacion.get(clave) or {}
        por_tabla[clave] = sum(si if respuestas.get(str(n)) else no for n, _, si, no in TABLAS[clave]['criterios'])
    if not por_tabla:
        return {}, None
    promedio = Decimal(sum(por_tabla.values())) / len(por_tabla)
    return por_tabla, promedio.quantize(Decimal('0.01'))
