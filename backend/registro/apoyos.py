"""Monto del apoyo de Manejo Forestal Sustentable (RO MFS 2026, numeral 7.2).

El monto no lo captura nadie: sale de lo que la persona marcó en el formulario FO-PB-501B
(estudios técnicos y certificaciones FSC) y de la superficie del predio.
Los textos de las opciones son los mismos que manda el frontend (camposFormulario.js).

Uso:
    calcular_apoyo_mfs(solicitud.datos_programa)
    → {'conceptos': [{'numero': 1, 'modalidad': '...', 'monto': 165000.0}], 'total': ..., 'primera': ..., 'segunda': ...}
Si la solicitud no encaja en ninguna modalidad de la tabla lanza ValueError con el motivo.
"""
from decimal import Decimal

PROGRAMA_MFS = 'manejo-forestal'  # clave del programa (registro_programa.clave)

# Opciones del formulario
MADERABLE = 'Maderable'
NO_MADERABLE = 'No Maderable'
PMF_COMBINADO = 'PMF Combinado'
UMA = 'Unidades para la Conservación de la Vida Silvestre maderables (UMA)'
DTU = 'Documento Técnico Unificado (DTU)'
PREVENTIVO = 'Informe preventivo'

FSC_MANEJO = 'Certificación para Manejo Forestal (de forma Grupal)'
FSC_CUSTODIA = 'Certificación para la Cadena de Custodia FSC'
FSC_MANT_MANEJO = 'Mantenimiento a la Certificación de manejo forestal en forma grupal'
FSC_MANT_CUSTODIA = 'Mantenimiento a la Certificación para la Cadena de Custodia'
FSC_SERVICIOS = 'Declaración de servicios ecosistémicos'

# Tabla A) Estudios Técnicos Forestales. Los dos PMF dependen de la superficie:
# (más de X hectáreas, número de modalidad en la RO, monto). Se revisa de la más grande a la más chica.
PMF_POR_SUPERFICIE = {
    MADERABLE: [
        (250, 1, 'PMF Maderable (más de 250 ha)', 165_000),
        (95, 3, 'PMF Maderable (más de 95 y hasta 250 ha)', 65_000),
        (7, 5, 'PMF Maderable (más de 7 y hasta 95 ha)', 30_000),
    ],
    PMF_COMBINADO: [
        (250, 2, 'PMF Maderable y Estudio de no maderables (más de 250 ha)', 175_000),
        (95, 4, 'PMF Maderable y Estudio de no maderables (más de 95 y hasta 250 ha)', 75_000),
        (7, 6, 'PMF Maderable y Estudio de no maderables (más de 7 y hasta 95 ha)', 30_000),
    ],
}
ETF_FIJOS = {
    NO_MADERABLE: (7, 'Estudio Técnico para el Aprovechamiento de Recursos Forestales no Maderables', 25_000),
    DTU: (8, 'Documento Técnico Unificado de Aprovechamiento Forestal Maderable', 175_000),
    UMA: (9, 'Unidades de Manejo de Vida Silvestre', 30_000),
    PREVENTIVO: (10, 'Informe Preventivo', 30_000),
}

# Tabla B) Certificación Internacional FSC. Donde la RO separa acompañamiento, certificación
# y administrador de recursos, aquí va la suma.
FSC = {
    FSC_MANEJO: (11, 'Certificación de manejo forestal FSC grupal', 210_000 + 350_000 + 40_000),
    FSC_CUSTODIA: (12, 'Certificación de cadena de custodia FSC', 60_000 + 80_000),
    FSC_MANT_MANEJO: (13, 'Mantenimiento a la certificación de manejo forestal grupal', 130_000),
    FSC_MANT_CUSTODIA: (14, 'Mantenimiento a la certificación de cadena de custodia', 95_600),
    FSC_SERVICIOS: (15, 'Declaración de servicios ecosistémicos', 20_000),
}

# Ministraciones (tabla de entregables del numeral 7.2): ETF 70% / 30%, FSC 50% / 50%
PRIMERA_ETF = Decimal('0.70')
PRIMERA_FSC = Decimal('0.50')


def _lista(datos, campo):
    valor = datos.get(campo) or []
    return valor if isinstance(valor, list) else [valor]


def _superficie(datos):
    try:
        return Decimal(str(datos.get('superficiePredio')))
    except Exception:
        return None


# Número de predios por grupo (tabla B): la certificación grupal pide 3 o más; su mantenimiento, 2 o más
MINIMO_PREDIOS_GRUPO = {FSC_MANEJO: 3, FSC_MANT_MANEJO: 2}


def calcular_apoyo_mfs(datos):
    estudios = _lista(datos, 'estudiosTecnicos')
    certificaciones = _lista(datos, 'certificacionesFsc')
    if not estudios and not certificaciones:
        raise ValueError('Elige al menos un estudio técnico o una certificación FSC.')

    # El PMF Combinado ya incluye el maderable y el estudio de no maderables: pedirlos juntos pagaría doble
    if PMF_COMBINADO in estudios and (MADERABLE in estudios or NO_MADERABLE in estudios):
        raise ValueError('El PMF Combinado ya incluye el maderable y el no maderable: elige solo el combinado.')

    conceptos = []  # (numero, modalidad, monto, porcentaje de la primera ministración)
    for opcion in estudios:
        if opcion in PMF_POR_SUPERFICIE:
            superficie = _superficie(datos)
            if superficie is None:
                raise ValueError('Escribe la superficie del predio para calcular el monto del Programa de Manejo.')
            fila = next((f for f in PMF_POR_SUPERFICIE[opcion] if superficie > f[0]), None)
            if not fila:
                raise ValueError('El Programa de Manejo Forestal solo se apoya en predios de más de 7 hectáreas (RO 7.2).')
            _, numero, modalidad, monto = fila
        elif opcion in ETF_FIJOS:
            numero, modalidad, monto = ETF_FIJOS[opcion]
        else:
            raise ValueError(f'"{opcion}" no es un estudio técnico de las Reglas de Operación.')
        conceptos.append((numero, modalidad, Decimal(monto), PRIMERA_ETF))

    grupales = [MINIMO_PREDIOS_GRUPO[c] for c in certificaciones if c in MINIMO_PREDIOS_GRUPO]
    if grupales:
        minimo = max(grupales)
        try:
            predios = int(str(datos.get('prediosGrupo', '')).strip())
        except ValueError:
            raise ValueError('Escribe el número de predios que integran el grupo de la certificación FSC.')
        if predios < minimo:
            raise ValueError(
                f'La certificación FSC grupal pide un grupo de al menos {minimo} predios (RO 7.2); escribiste {predios}.'
            )

    for opcion in certificaciones:
        if opcion not in FSC:
            raise ValueError(f'"{opcion}" no es una certificación de las Reglas de Operación.')
        numero, modalidad, monto = FSC[opcion]
        conceptos.append((numero, modalidad, Decimal(monto), PRIMERA_FSC))

    # Cada modalidad se apoya una sola vez (columna "Número máximo de apoyos" = 1); el set quita repetidos
    conceptos = sorted(set(conceptos))
    total = sum(c[2] for c in conceptos)
    primera = sum(c[2] * c[3] for c in conceptos)
    return {
        'conceptos': [{'numero': n, 'modalidad': m, 'monto': float(monto)} for n, m, monto, _ in conceptos],
        'total': float(total),
        'primera': float(primera),
        'segunda': float(total - primera),
    }
