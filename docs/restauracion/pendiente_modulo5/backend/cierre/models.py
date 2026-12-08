# Módulo 5 · Cierre (servicios 5.1 a 5.5)
#   HU-5.2-01 Verificación técnica final → VerificacionFinal + EvidenciaVerificacion (Delegación Regional)
# Por ahora solo Restauración Hidrológico-Forestal: es el programa cuyas RO piden medir en campo cuánto
# se hizo y ajustar el pago con ese porcentaje (RO RHF 7.2, 8.1.9 b num. 15 y c num. 4, 10.1 n, o, t, u).
import hashlib
import json
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from aprobacion.models import Concepto, DiagnosticoTecnico, FORMATOS_FOTO, es_rhf
from registro.apoyos import RFI_UNO, calcular_apoyo_rhf
from registro.models import Solicitud
from registro.plazos import sumar_dias_habiles, ultimo_dia_habil
from seguimiento.models import Reporte, formalizacion_de

PORCENTAJE_MINIMO = Decimal('70')  # RO RHF 8.1.9 c) num. 4 y 10.1 u): no se aceptan ajustes menores al 70%
CIEN = Decimal('100')

# Lista de verificación de la visita final. (clave, texto, inciso de la RO)
LISTA_VERIFICACION = [
    ('obligatoria', 'Realizó la actividad obligatoria del concepto: reforestación, replante u obras de conservación '
                    'de suelos del PTRFI', 'RO 7.2.1 a 7.2.3, inciso c'),
    ('alternas', 'Realizó las actividades alternas comprometidas (una en Bosques de agua; dos en Restauración '
                 'Integral modalidad dos y en Preservación)', 'RO 7.2.1.2 c, 7.2.2 c y 7.2.3 c'),
    ('dentro_poligono', 'Los trabajos están dentro de los polígonos dictaminados como procedentes', 'RO 8.1.7 h y 8.1.8 j'),
    ('densidad', 'Respeta el área mínima por planta y las densidades de plantación del ecosistema', 'RO 8.1.8 g y 10.1 u'),
    ('planta_establecida', 'La planta que entregó PROBOSQUE quedó establecida en el predio', 'RO 8.1.7 k y 8.1.9 c num. 5'),
]


def fecha_limite_actividades(solicitud):
    """RO RHF 10.1 t): último día hábil de septiembre; de octubre si tiene Restauración Integral modalidad uno."""
    diagnostico = DiagnosticoTecnico.objects.filter(solicitud=solicitud).first()
    conceptos = diagnostico.hectareas_por_concepto() if diagnostico else {}
    mes = 10 if RFI_UNO in conceptos else 9
    return ultimo_dia_habil(solicitud.convocatoria.ejercicio, mes)


def fecha_limite_verificacion(solicitud):
    """RO RHF 10.1 t): la Delegación entrega el formato de verificación 10 días hábiles después."""
    return sumar_dias_habiles(fecha_limite_actividades(solicitud), 10)


def motivo_sin_verificacion(s):
    """Por qué todavía no se puede registrar (o ya no se puede corregir) la verificación final, o '' si sí se puede.
    La pantalla lo muestra antes del formulario y clean() lo usa para rechazar."""
    if not es_rhf(s):
        return 'La verificación técnica final está, por ahora, en el programa Restauración Hidrológico-Forestal.'
    # Son dos registros distintos: el contrato que estructura la Unidad Jurídica (superficie, HU-2.7-01) y la
    # formalización con la firma (HU-2.8-01). El Comité puede formalizar sin que Jurídica guarde el contrato,
    # por eso se dice cuál de los dos falta y en qué pantalla se resuelve.
    if not hasattr(s, 'contrato'):
        return ('Falta el contrato de adhesión de la Unidad Jurídica en el sistema (pantalla "Contratos", HU-2.7-01): '
                'la verificación compara las hectáreas trabajadas contra su superficie. Jurídica puede generarlo '
                'aunque el contrato ya esté formalizado.')
    if formalizacion_de(s) is None:
        return ('Falta formalizar el contrato de adhesión (pantalla "Formalización" del Comité, HU-2.8-01): '
                'la verificación se hace después de la firma.')
    if not Reporte.objects.filter(solicitud=s, tipo=Reporte.Tipo.FINAL).exists():
        return ('La persona beneficiaria todavía no informa el término de sus actividades (informe final, RO 10.1 t). '
                'La verificación se hace después de ese aviso: la persona lo envía en "Mis solicitudes".')
    if s.ministraciones.filter(numero__gt=1).exclude(estado='PROGRAMADA').exists():
        return 'La segunda ministración ya se tramitó: la verificación ya no se modifica.'
    return ''


def lista_de(solicitud):
    """La pregunta de la planta solo aplica si se entregó planta (HU-3.3-01)."""
    con_planta = entrego_planta(solicitud)
    return [c for c in LISTA_VERIFICACION if c[0] != 'planta_establecida' or con_planta]


def entrego_planta(solicitud):
    return solicitud.vales_planta.filter(entregado_el__isnull=False).exists()


class VerificacionFinal(models.Model):
    """HU-5.2-01 · Inspección final en campo que registra la Delegación Regional (RO RHF 10.1 n): cuánta
    superficie se trabajó de la que dice el contrato, la lista de verificación y fotografías.
    El sistema calcula el porcentaje y decide (la persona técnica no lo elige):
      CONCLUIDO       → 100%: se paga completa la segunda ministración (30%)
      AJUSTE          → de 70% a menos de 100%: la segunda ministración se ajusta a la parte proporcional
                        (RO 7.2: "o en su caso la parte proporcional del porcentaje realizado")
      INCUMPLIMIENTO  → menos de 70% o un punto de la lista en "No": no hay segunda ministración y procede
                        el reintegro (RO 8.1.9 c num. 4 y 5), que registra la Unidad Jurídica (HU-4.2-01)."""

    class Resultado(models.TextChoices):
        CONCLUIDO = 'CONCLUIDO', 'Concluyó todas las actividades'
        AJUSTE = 'AJUSTE', 'Concluyó con ajuste de superficie'
        INCUMPLIMIENTO = 'INCUMPLIMIENTO', 'Incumplimiento: procede reintegro'

    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, primary_key=True, related_name='verificacion_final')
    fecha_visita = models.DateField()
    tecnico = models.CharField(max_length=150)
    superficie_trabajada = models.DecimalField(max_digits=10, decimal_places=2, help_text='Hectáreas trabajadas.')
    plantas_establecidas = models.PositiveIntegerField(null=True, blank=True)
    sobrevivencia = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    respuestas = models.JSONField(default=dict, blank=True)  # {"obligatoria": true, "alternas": false, ...}
    observaciones = models.TextField(blank=True)
    # Lo calcula el sistema
    superficie_contratada = models.DecimalField(max_digits=10, decimal_places=2, editable=False)
    porcentaje = models.DecimalField(max_digits=6, decimal_places=2, editable=False)
    resultado = models.CharField(max_length=15, choices=Resultado.choices, editable=False)
    monto_final = models.DecimalField(max_digits=12, decimal_places=2, editable=False)  # apoyo ajustado
    registrada_el = models.DateField(default=timezone.localdate, editable=False)
    # HU-5.2-01: la Delegación "registra y firma digitalmente" la verificación. Firma electrónica simple:
    # el técnico marca "Firmo el acta" y el sistema guarda la fecha y hora y una huella SHA-256 de lo capturado.
    # Si alguien cambia un dato después, la huella ya no coincide (ver huella_valida()).
    firmada_en = models.DateTimeField(null=True, blank=True, editable=False)
    huella = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        verbose_name = 'verificación técnica final'
        verbose_name_plural = 'verificaciones técnicas finales'

    def __str__(self):
        return f'Verificación final de {self.solicitud}'

    def contenido_firmado(self):
        """Lo que ampara la firma: los datos de la visita y el resultado, en un orden fijo."""
        return json.dumps({
            'folio': self.solicitud.folio, 'fecha_visita': str(self.fecha_visita), 'tecnico': self.tecnico,
            'superficie_trabajada': str(self.superficie_trabajada), 'superficie_contratada': str(self.superficie_contratada),
            'porcentaje': str(self.porcentaje), 'resultado': self.resultado, 'respuestas': self.respuestas,
            'observaciones': self.observaciones, 'firmada_en': self.firmada_en.isoformat() if self.firmada_en else '',
        }, sort_keys=True, ensure_ascii=False)

    def firmar(self):
        self.firmada_en = timezone.now()
        self.huella = hashlib.sha256(self.contenido_firmado().encode('utf-8')).hexdigest()

    def huella_valida(self):
        return bool(self.huella) and self.huella == hashlib.sha256(self.contenido_firmado().encode('utf-8')).hexdigest()

    def listas_que_aplican(self):
        """La pregunta de la planta solo aplica si se entregó planta (HU-3.3-01)."""
        return lista_de(self.solicitud)

    def clean(self):
        if not self.solicitud_id:
            return
        s = self.solicitud
        motivo = motivo_sin_verificacion(s)
        if motivo:
            raise ValidationError(motivo)
        formalizacion = formalizacion_de(s)
        errores = {}
        if self.fecha_visita:
            if self.fecha_visita > timezone.localdate():
                errores['fecha_visita'] = 'La fecha de la visita no puede ser posterior a hoy.'
            elif self.fecha_visita < formalizacion.firmado_el:
                errores['fecha_visita'] = f'La visita no puede ser anterior a la firma del contrato ({formalizacion.firmado_el:%d/%m/%Y}).'
        contratada = s.contrato.superficie
        if self.superficie_trabajada is not None:
            if self.superficie_trabajada < 0:
                errores['superficie_trabajada'] = 'Las hectáreas no pueden ser negativas.'
            elif self.superficie_trabajada > contratada:
                errores['superficie_trabajada'] = (f'No puede pasar de la superficie del contrato ({float(contratada):g} ha): '
                                                   'lo trabajado fuera de los polígonos asignados no cuenta (RO 8.1.8 j).')
        if self.sobrevivencia is not None and not 0 <= self.sobrevivencia <= 100:
            errores['sobrevivencia'] = 'La sobrevivencia es un porcentaje entre 0 y 100.'
        if not (self.tecnico or '').strip():
            errores['tecnico'] = 'Escribe el nombre de la persona técnica que hizo la visita.'
        sin = [texto for clave, texto, _ in self.listas_que_aplican() if not isinstance((self.respuestas or {}).get(clave), bool)]
        if sin:
            errores['respuestas'] = ['Contesta Sí o No en toda la lista de verificación. Faltan:', *sin]
        if errores:
            raise ValidationError(errores)
        self.calcular()

    def calcular(self):
        """Porcentaje, resultado y monto final. El monto final es el apoyo con la superficie trabajada."""
        s = self.solicitud
        self.superficie_contratada = s.contrato.superficie
        self.porcentaje = (self.superficie_trabajada * CIEN / self.superficie_contratada).quantize(Decimal('0.01')) \
            if self.superficie_contratada else Decimal(0)
        falla_lista = any((self.respuestas or {}).get(clave) is False for clave, _, _ in self.listas_que_aplican())
        total = s.monto_aprobado or Decimal(0)
        if self.porcentaje < PORCENTAJE_MINIMO or falla_lista:
            self.resultado = self.Resultado.INCUMPLIMIENTO
            self.monto_final = (total * Decimal('0.70')).quantize(Decimal('0.01'))  # solo lo ya ministrado
        elif self.porcentaje >= CIEN:
            self.resultado = self.Resultado.CONCLUIDO
            self.monto_final = total
        else:
            self.resultado = self.Resultado.AJUSTE
            # Mismo cálculo de la RO 7.2 con las hectáreas trabajadas, repartidas en proporción a cada concepto
            self.monto_final = (total * self.porcentaje / CIEN).quantize(Decimal('0.01'))

    @property
    def segunda_ministracion(self):
        """Lo que queda por pagar: monto final menos la primera ministración (70%). Nunca negativo."""
        if self.resultado == self.Resultado.INCUMPLIMIENTO:
            return Decimal(0)
        primera = self.solicitud.ministraciones.filter(numero=1).first()
        pagado = primera.monto if primera else (self.solicitud.monto_aprobado or 0) * Decimal('0.70')
        return max(Decimal(0), (self.monto_final - pagado).quantize(Decimal('0.01')))


class EvidenciaVerificacion(models.Model):
    """Fotografías de la verificación final en campo."""
    verificacion = models.ForeignKey(VerificacionFinal, on_delete=models.CASCADE, related_name='evidencias')
    foto = models.FileField(upload_to='verificaciones/fotos/%Y/%m/')

    class Meta:
        verbose_name = 'evidencia de la verificación'
        verbose_name_plural = 'evidencias de verificaciones'

    def clean(self):
        if self.foto and not self.foto.name.lower().endswith(FORMATOS_FOTO):
            raise ValidationError({'foto': 'Las evidencias deben ser fotografías JPG o PNG.'})


def registrar_verificacion(solicitud, datos, fotos, firmo=False):
    """Crea o corrige la verificación final con sus fotos (todo o nada) y ajusta la segunda ministración.
    firmo: el técnico marcó "Firmo el acta" (HU-5.2-01). Sin firma no se registra."""
    verificacion = VerificacionFinal.objects.filter(solicitud=solicitud).first()
    nueva = verificacion is None
    if nueva:
        verificacion = VerificacionFinal(solicitud=solicitud)
    for campo, valor in datos.items():
        setattr(verificacion, campo, valor)
    errores = {}
    for foto in fotos:
        if not foto.name.lower().endswith(FORMATOS_FOTO):
            errores['fotos'] = f'{foto.name}: las evidencias deben ser fotografías JPG o PNG.'
    if nueva and not fotos:
        errores['fotos'] = 'Adjunta al menos una fotografía de la verificación como evidencia.'
    if not firmo:
        errores['firmo'] = 'Marca "Firmo el acta" para firmar electrónicamente la verificación.'
    verificacion.full_clean(exclude=['superficie_contratada', 'porcentaje', 'resultado', 'monto_final'])
    if errores:
        raise ValidationError(errores)

    with transaction.atomic():
        verificacion.save()
        for foto in fotos:
            EvidenciaVerificacion.objects.create(verificacion=verificacion, foto=foto)
        ajustar_segunda_ministracion(verificacion)
        verificacion.firmar()  # al final: la huella ampara el resultado ya calculado
        verificacion.save(update_fields=['firmada_en', 'huella'])
        nota = (f'La Delegación Regional {"registró" if nueva else "corrigió"} la verificación técnica final del '
                f'{verificacion.fecha_visita:%d/%m/%Y}: {float(verificacion.superficie_trabajada):g} de '
                f'{float(verificacion.superficie_contratada):g} ha ({verificacion.porcentaje}%). '
                f'{verificacion.get_resultado_display()}. Acta firmada por {verificacion.tecnico} '
                f'(huella {verificacion.huella[:12]}…).')
        if verificacion.resultado == VerificacionFinal.Resultado.AJUSTE:
            nota += f' Apoyo ajustado a ${verificacion.monto_final:,.2f}.'
        solicitud.anotar(nota, evento='VERIFICACION_FINAL')
    return verificacion


def ajustar_segunda_ministracion(verificacion):
    """La segunda ministración (si ya está programada y sin trámite) toma el monto del ajuste."""
    segunda = verificacion.solicitud.ministraciones.filter(numero=2, estado='PROGRAMADA').first()
    if segunda is not None:
        segunda.monto = verificacion.segunda_ministracion
        segunda.save(update_fields=['monto'])


# ---------- Comité de Admisión y Seguimiento: cola de atención ----------
# RO RHF 9.4.1: Presidencia, Secretaría Técnica y Vocales tienen voz y voto; en empate la Presidencia tiene
# voto de calidad. Para que el Comité no revise todo junto, cada expediente que llega al listado (dictamen
# jurídico favorable) se le asigna a UN integrante, repartiendo parejo: así cada quien tiene su cola.
# Las cuentas son de demostración (igual que src/datos/usuarios.js).
MIEMBROS_COMITE = [
    {'correo': 'comite@probosque.test', 'nombre': 'Secretaría Técnica', 'cargo': 'Secretaría Técnica'},
    {'correo': 'vocal.conafor@probosque.test', 'nombre': 'Vocal CONAFOR', 'cargo': 'Vocal'},
    {'correo': 'vocal.semarnat@probosque.test', 'nombre': 'Vocal SEMARNAT', 'cargo': 'Vocal'},
    {'correo': 'vocal.uach@probosque.test', 'nombre': 'Vocal UACh', 'cargo': 'Vocal'},
]
PRESIDENCIA = {'correo': 'presidente@probosque.test', 'nombre': 'Presidencia del Comité', 'cargo': 'Presidencia'}
CORREOS_COMITE = [m['correo'] for m in MIEMBROS_COMITE]


class RevisionComite(models.Model):
    """Un expediente asignado a un integrante del Comité para que lo revise antes de aprobar el listado."""

    class Voto(models.TextChoices):
        A_FAVOR = 'A_FAVOR', 'A favor'
        EN_CONTRA = 'EN_CONTRA', 'En contra'

    solicitud = models.OneToOneField(Solicitud, on_delete=models.CASCADE, related_name='revision_comite')
    miembro = models.EmailField()  # correo del integrante (MIEMBROS_COMITE)
    asignada_el = models.DateField(default=timezone.localdate)
    voto = models.CharField(max_length=10, choices=Voto.choices, blank=True)
    comentario = models.TextField(blank=True)
    revisada_el = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = 'revisión del Comité'
        verbose_name_plural = 'revisiones del Comité'
        ordering = ['asignada_el', 'solicitud_id']

    def __str__(self):
        return f'{self.solicitud} → {self.miembro}'

    def clean(self):
        if self.voto == self.Voto.EN_CONTRA and not self.comentario.strip():
            raise ValidationError({'comentario': 'Explica por qué votas en contra: queda en el acta del Comité.'})


def repartir_cola():
    """Asigna los expedientes con dictamen jurídico favorable que nadie tiene, en orden de llegada, al
    integrante que lleva menos expedientes asignados en total (si empatan, el primero de la lista): así a cada
    quien le toca un número parejo aunque unos voten más rápido que otros. Regresa cuántos asignó."""
    nuevas = (Solicitud.objects.filter(estado=Solicitud.Estado.JURIDICO_FAVORABLE, revision_comite__isnull=True)
              .order_by('fecha_registro', 'recibida_en', 'id'))
    carga = {c: RevisionComite.objects.filter(miembro=c).count() for c in CORREOS_COMITE}
    asignadas = 0
    for solicitud in nuevas:
        miembro = min(CORREOS_COMITE, key=lambda c: (carga[c], CORREOS_COMITE.index(c)))
        RevisionComite.objects.create(solicitud=solicitud, miembro=miembro)
        carga[miembro] += 1
        asignadas += 1
    return asignadas


def pendientes_de_revision(solicitudes):
    """Folios de las solicitudes que tienen revisión asignada y sin voto: el listado no se aprueba así."""
    return list(RevisionComite.objects.filter(solicitud__in=solicitudes, revisada_el__isnull=True)
                .values_list('solicitud__folio', flat=True))


# ---------- HU-5.1-01 · Cierre del expediente e informe final ----------

def motivo_sin_cierre(s):
    """Por qué todavía no se puede cerrar el expediente ('' = ya se puede). El cierre lo acuerda el Comité
    (lo registra la Presidencia) cuando la persona cumplió lo comprometido (RO 8.2: graduación)."""
    if s.estado != Solicitud.Estado.BENEFICIARIO:
        return 'Solo se cierran expedientes de personas beneficiarias.'
    if CierreExpediente.objects.filter(solicitud=s).exists():
        return 'El expediente ya está cerrado.'
    if formalizacion_de(s) is None:
        return 'Falta formalizar el contrato (Formalización, HU-2.8-01).'
    if es_rhf(s):
        if not VerificacionFinal.objects.filter(solicitud=s).exists():
            return 'Falta la verificación final en campo de la Delegación (HU-5.2-01).'
    elif not s.inspecciones.filter(obligacion='FINAL', resultado='CUMPLE').exists():
        return 'Falta la inspección de obligaciones finales que cumple (Seguimiento, HU-3.2-01).'
    ministraciones = list(s.ministraciones.all())
    if not ministraciones:
        return 'El Comité todavía no asigna las ministraciones (HU-4.1-01).'
    por_pagar = [m.numero for m in ministraciones if m.estado != 'PAGADA' and m.monto > 0]
    if por_pagar:
        return f'Faltan por pagar las ministraciones {", ".join(map(str, por_pagar))} (HU-4.1-03).'
    return ''


class CierreExpediente(models.Model):
    """HU-5.1-01 · La Presidencia del Comité registra el acuerdo de cierre del expediente. Se guarda una foto
    del resultado (informe) para el informe final y para el Padrón Único (HU-5.3-01)."""

    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, primary_key=True, related_name='cierre')
    cerrado_el = models.DateField(default=timezone.localdate)
    acuerdo = models.TextField()  # número o texto del acuerdo del Comité
    informe = models.JSONField(default=dict)  # montos, ministraciones, reportes, inspecciones, verificación

    class Meta:
        verbose_name = 'cierre de expediente'
        verbose_name_plural = 'cierres de expedientes'

    def __str__(self):
        return f'Cierre de {self.solicitud}'


def informe_de(s):
    """Números finales del expediente (lo que se imprime en el informe final y se exporta al padrón)."""
    pagadas = [m for m in s.ministraciones.all() if m.estado == 'PAGADA']
    verificacion = VerificacionFinal.objects.filter(solicitud=s).first()
    return {
        'monto_aprobado': float(s.monto_aprobado or 0),
        'total_pagado': float(sum((m.importe or m.monto) for m in pagadas)),
        'ministraciones_pagadas': len(pagadas),
        'reportes': s.reportes.count(),
        'inspecciones': s.inspecciones.count(),
        'porcentaje_verificado': float(verificacion.porcentaje) if verificacion else None,
        'formalizado_el': formalizacion_de(s).firmado_el.isoformat(),
    }


def cerrar_expediente(s, acuerdo):
    motivo = motivo_sin_cierre(s)
    if motivo:
        raise ValidationError(motivo)
    if not (acuerdo or '').strip():
        raise ValidationError({'acuerdo': 'Escribe el acuerdo del Comité con el que se cierra el expediente.'})
    with transaction.atomic():
        cierre = CierreExpediente.objects.create(solicitud=s, acuerdo=acuerdo.strip(), informe=informe_de(s))
        s.anotar(f'El Comité cerró el expediente (acuerdo: {cierre.acuerdo}). La persona concluyó el programa.',
                 evento='EXPEDIENTE_CERRADO')
    return cierre
