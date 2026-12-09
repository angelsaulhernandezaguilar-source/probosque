# Módulo 5 · Cierre (servicios 5.1 a 5.5)
#   HU-5.2-01 Verificación técnica final       → VerificacionFinal (la registra y firma la Delegación Regional)
#   HU-5.1-01 Cierre de expediente e informe    → Cierre + expediente_de() + informe_estadistico() (Instancia Ejecutora)
#   HU-5.3-01 Envío al Padrón Único             → Cierre.padron_enviado_el (Instancia Ejecutora)
#   HU-5.4-01 Certificado de graduación         → Certificado (se genera con la plantilla del frontend)
#   HU-5.5-01 Formalización y distribución      → Certificado: firmas, PDF firmado, plazo y envío
# Todo cuelga de Solicitud, igual que los módulos 2 a 4. Las reglas viven en clean().
# El orden es: verificación final que cumple → cierre CONCLUIDO → padrón y certificado.
import hashlib
import hmac
import json
from datetime import timezone as dt_timezone

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from finanzas.models import Ministracion, SoporteMinistracion
from registro.apoyos import PROGRAMA_MFS
from registro.models import Solicitud
from registro.plazos import sumar_dias_habiles
from seguimiento.models import Reporte, es_pdf, formalizacion_de

# Por definir con PROBOSQUE: las RO no fijan el plazo para entregar el certificado. Se cuenta desde que se genera.
PLAZO_ENTREGA_CERTIFICADO = 10  # días hábiles


def requiere_beneficiario_formalizado(solicitud, que):
    if solicitud.estado != Solicitud.Estado.BENEFICIARIO:
        raise ValidationError(f'{que} solo aplica a personas beneficiarias (aprobadas por el Comité).')
    if formalizacion_de(solicitud) is None:
        raise ValidationError(f'{que} necesita el contrato de adhesión formalizado (HU-2.8-01).')


# ---------- HU-5.2-01 · Verificación técnica final ----------

class VerificacionFinal(models.Model):
    """Inspección final en campo que registra y firma la Delegación Regional. Revisa uno por uno los compromisos
    del contrato de adhesión; si todos se cumplen, el resultado es CUMPLE y el expediente se puede cerrar.
    Firma digital: al firmar se guarda un sello HMAC-SHA256 del contenido con la llave del servidor. Si alguien
    cambia un dato después (en la base o en el admin), el sello deja de coincidir (sello_valido = False).
    No sustituye a la e.firma del SAT; cuando PROBOSQUE la integre, solo cambia firmar()."""

    class Resultado(models.TextChoices):
        CUMPLE = 'CUMPLE', 'Cumple sus compromisos'
        NO_CUMPLE = 'NO_CUMPLE', 'No cumple sus compromisos'

    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, primary_key=True, related_name='verificacion_final')
    fecha = models.DateField(help_text='Día de la visita de campo.')
    compromisos = models.JSONField(default=list, help_text='[{"texto": "...", "cumplido": true}] del contrato.')
    resultado = models.CharField(max_length=10, choices=Resultado.choices)
    observaciones = models.TextField(blank=True)
    acta = models.FileField(upload_to='cierre/verificaciones/%Y/', blank=True)  # acta o fotos de la visita (PDF)
    firmante = models.CharField(max_length=200)  # nombre de quien inspeccionó
    cargo = models.CharField(max_length=150)
    firmada_el = models.DateTimeField(null=True, blank=True, editable=False)
    sello = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        verbose_name = 'verificación técnica final'
        verbose_name_plural = 'verificaciones técnicas finales'

    def __str__(self):
        return f'Verificación final · {self.solicitud}'

    def _contenido(self):
        datos = [self.solicitud.folio, str(self.fecha), self.compromisos, self.resultado, self.observaciones.strip(),
                 self.firmante.strip(), self.cargo.strip(),
                 # En UTC: Postgres la regresa así, y el texto sellado debe ser idéntico al releerla
                 self.firmada_el.astimezone(dt_timezone.utc).isoformat() if self.firmada_el else '']
        return json.dumps(datos, ensure_ascii=False, sort_keys=True).encode()

    def firmar(self):
        self.firmada_el = timezone.now()
        self.sello = hmac.new(settings.SECRET_KEY.encode(), self._contenido(), hashlib.sha256).hexdigest()

    @property
    def sello_valido(self):
        if not self.sello:
            return False
        esperado = hmac.new(settings.SECRET_KEY.encode(), self._contenido(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(esperado, self.sello)

    def clean(self):
        if not self.solicitud_id:
            return
        solicitud = self.solicitud
        requiere_beneficiario_formalizado(solicitud, 'La verificación final')
        if Cierre.objects.filter(solicitud=solicitud).exists():
            raise ValidationError('El expediente ya está cerrado: la verificación final ya no se cambia.')
        anterior = VerificacionFinal.objects.filter(pk=self.pk).first()
        if anterior and anterior.resultado == self.Resultado.CUMPLE:
            raise ValidationError('La verificación final ya se firmó con resultado "cumple"; no se vuelve a registrar.')
        if not Reporte.objects.filter(solicitud=solicitud, tipo=Reporte.Tipo.FINAL).exists():
            raise ValidationError('La persona beneficiaria todavía no envía su informe final de actividades (HU-3.1-01).')

        errores = {}
        formalizacion = formalizacion_de(solicitud)
        if self.fecha:
            if self.fecha > timezone.localdate():
                errores['fecha'] = 'La fecha de la visita no puede ser posterior a hoy.'
            elif self.fecha < formalizacion.firmado_el:
                errores['fecha'] = f'La visita no puede ser anterior a la firma del contrato ({formalizacion.firmado_el:%d/%m/%Y}).'
        lista = self.compromisos if isinstance(self.compromisos, list) else []
        if not lista or not all(isinstance(c, dict) and str(c.get('texto', '')).strip() and isinstance(c.get('cumplido'), bool) for c in lista):
            errores['compromisos'] = 'Marca si se cumplió cada compromiso del contrato.'
        elif self.resultado == self.Resultado.CUMPLE and not all(c['cumplido'] for c in lista):
            errores['resultado'] = 'Hay compromisos sin cumplir: el resultado no puede ser "cumple".'
        elif self.resultado == self.Resultado.NO_CUMPLE and all(c['cumplido'] for c in lista):
            errores['resultado'] = 'Todos los compromisos están cumplidos: el resultado debe ser "cumple".'
        if self.resultado == self.Resultado.NO_CUMPLE and not self.observaciones.strip():
            errores['observaciones'] = 'Explica qué compromisos no se cumplieron.'
        if not self.firmante.strip():
            errores['firmante'] = 'Escribe el nombre de quien firma la verificación.'
        if not self.cargo.strip():
            errores['cargo'] = 'Escribe el cargo de quien firma.'
        if self.acta and not es_pdf(self.acta):
            errores['acta'] = 'El acta de la visita debe ser un PDF.'
        if errores:
            raise ValidationError(errores)


# ---------- HU-5.1-01 · Expediente comprobatorio y cierre ----------

def expediente_de(solicitud):
    """Documentos que se generaron durante el trámite, con lo que falta para cerrar como CONCLUIDO.
    [{'etapa', 'documento', 'listo': bool, 'detalle'}]. Lo usan la pantalla y Cierre.clean()."""
    formalizacion = formalizacion_de(solicitud)
    dictamenes = list(solicitud.dictamenes.all())
    ministraciones = list(solicitud.ministraciones.all())
    pagadas = [m for m in ministraciones if m.estado == Ministracion.Estado.PAGADA]
    reportes = list(solicitud.reportes.all())
    informe_final = any(r.tipo == Reporte.Tipo.FINAL for r in reportes)
    verificacion = VerificacionFinal.objects.filter(solicitud=solicitud).first()
    reintegros = solicitud.reintegros.count()
    lista = [
        {'etapa': 'Registro', 'documento': 'Solicitud y documentos del registro', 'listo': solicitud.documentos.exists(),
         'detalle': f'{solicitud.documentos.count()} archivo(s)'},
        {'etapa': 'Aprobación', 'documento': 'Dictámenes', 'listo': bool(dictamenes),
         'detalle': f'{len(dictamenes)} dictamen(es)'},
        {'etapa': 'Aprobación', 'documento': 'Aprobación del Comité (folio de proyecto)', 'listo': bool(solicitud.folio_proyecto),
         'detalle': solicitud.folio_proyecto or 'Sin folio de proyecto'},
        {'etapa': 'Aprobación', 'documento': 'Contrato de adhesión firmado', 'listo': formalizacion is not None,
         'detalle': f'Firmado el {formalizacion.firmado_el:%d/%m/%Y}' if formalizacion else 'Sin formalizar'},
        {'etapa': 'Seguimiento', 'documento': 'Reportes de cumplimiento e informe final', 'listo': informe_final,
         'detalle': f'{len(reportes)} reporte(s)' + ('' if informe_final else ', falta el informe final')},
        {'etapa': 'Finanzas', 'documento': 'Ministraciones pagadas', 'listo': bool(ministraciones) and len(pagadas) == len(ministraciones),
         'detalle': f'{len(pagadas)} de {len(ministraciones)} pagada(s)' if ministraciones else 'Sin ministraciones asignadas'},
        {'etapa': 'Finanzas', 'documento': 'Sin reintegros requeridos', 'listo': reintegros == 0,
         'detalle': 'Ninguno' if reintegros == 0 else f'{reintegros} reintegro(s) requerido(s)'},
        {'etapa': 'Cierre', 'documento': 'Verificación técnica final firmada', 'listo': bool(verificacion and verificacion.resultado == VerificacionFinal.Resultado.CUMPLE),
         'detalle': verificacion.get_resultado_display() if verificacion else 'Sin registrar'},
    ]
    if solicitud.convocatoria.programa.clave == PROGRAMA_MFS:
        # RO MFS 8.2: la graduación pide el entregable. Puede llegar como reporte de la persona beneficiaria
        # (HU-3.1-01) o como soporte de la segunda ministración (HU-4.1-02).
        entregable = (any(r.tipo == Reporte.Tipo.ENTREGABLE for r in reportes)
                      or SoporteMinistracion.objects.filter(ministracion__solicitud=solicitud,
                                                            tipo=SoporteMinistracion.Tipo.ENTREGABLE).exists())
        lista.insert(5, {'etapa': 'Seguimiento', 'documento': 'Entregable del concepto aprobado (RO MFS 8.2)',
                         'listo': entregable,
                         'detalle': 'Entregado' if entregable else 'Falta la bitácora o autorización (ETF) o la solicitud de auditoría (FSC)'})
    return lista


class Cierre(models.Model):
    """La Instancia Ejecutora consolida el expediente y concluye el proyecto.
    CONCLUIDO: cumplió todo (cada punto del expediente listo); pasa al Padrón Único y recibe su certificado.
    NO_CONCLUIDO: se cierra por incumplimiento, con el motivo; no recibe certificado.
    Un cierre registrado ya no se edita (es la constancia final del expediente)."""

    class Resultado(models.TextChoices):
        CONCLUIDO = 'CONCLUIDO', 'Concluido satisfactoriamente'
        NO_CONCLUIDO = 'NO_CONCLUIDO', 'Cerrado por incumplimiento'

    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, primary_key=True, related_name='cierre')
    resultado = models.CharField(max_length=15, choices=Resultado.choices)
    observaciones = models.TextField(blank=True)
    cerrado_el = models.DateField(default=timezone.localdate, editable=False)
    # HU-5.3-01: fecha en que se exportó al Padrón Único del Gobierno del Estado de México
    padron_enviado_el = models.DateField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-cerrado_el']
        verbose_name = 'cierre de expediente'
        verbose_name_plural = 'cierres de expedientes'

    def __str__(self):
        return f'Cierre · {self.solicitud}'

    def clean(self):
        if not self.solicitud_id:
            return
        if self.solicitud.estado == Solicitud.Estado.BAJA:
            # N9: el expediente de una baja se cierra, pero nunca como concluido (no se gradúa)
            if self.resultado == self.Resultado.CONCLUIDO:
                raise ValidationError('La persona fue dada de baja: su expediente se cierra como no concluido.')
        else:
            requiere_beneficiario_formalizado(self.solicitud, 'El cierre del expediente')
        if not self._state.adding:
            raise ValidationError('El expediente ya está cerrado.')
        if self.resultado == self.Resultado.CONCLUIDO:
            faltan = [p['documento'] for p in expediente_de(self.solicitud) if not p['listo']]
            if faltan:
                raise ValidationError('No se puede concluir; falta: ' + '; '.join(faltan) + '.')
        elif not self.observaciones.strip():
            raise ValidationError({'observaciones': 'Explica por qué se cierra el expediente sin concluir.'})


def _relacion(solicitud, nombre):
    """solicitud.cierre lanza una excepción si no existe; esto regresa None (como el ?. de JavaScript)."""
    try:
        return getattr(solicitud, nombre)
    except models.ObjectDoesNotExist:
        return None


def informe_estadistico():
    """Informe de cumplimiento por programa y ejercicio fiscal (HU-5.1-01). Una fila por convocatoria."""
    filas = {}
    beneficiarias = (Solicitud.objects.filter(folio_proyecto__isnull=False)
                     .select_related('convocatoria__programa', 'cierre', 'verificacion_final', 'certificado'))
    for s in Solicitud.objects.select_related('convocatoria__programa'):
        clave = (s.convocatoria.programa.clave, s.convocatoria.fecha_apertura.year)
        filas.setdefault(clave, {
            'programa': s.convocatoria.programa.clave, 'programa_nombre': s.convocatoria.programa.nombre,
            'ejercicio': clave[1], 'solicitudes': 0, 'beneficiarios': 0, 'monto_aprobado': 0, 'monto_pagado': 0,
            'verificados_cumplen': 0, 'verificados_no_cumplen': 0, 'concluidos': 0, 'no_concluidos': 0,
            'en_proceso': 0, 'en_padron': 0, 'certificados_entregados': 0,
        })['solicitudes'] += 1
    for s in beneficiarias:
        f = filas[(s.convocatoria.programa.clave, s.convocatoria.fecha_apertura.year)]
        f['beneficiarios'] += 1
        f['monto_aprobado'] += float(s.monto_aprobado or 0)
        f['monto_pagado'] += float(s.ministraciones.filter(estado=Ministracion.Estado.PAGADA).aggregate(t=Sum('importe'))['t'] or 0)
        verificacion = _relacion(s, 'verificacion_final')
        if verificacion:
            f['verificados_cumplen' if verificacion.resultado == VerificacionFinal.Resultado.CUMPLE else 'verificados_no_cumplen'] += 1
        cierre = _relacion(s, 'cierre')
        if cierre is None:
            f['en_proceso'] += 1
        elif cierre.resultado == Cierre.Resultado.CONCLUIDO:
            f['concluidos'] += 1
            f['en_padron'] += bool(cierre.padron_enviado_el)
        else:
            f['no_concluidos'] += 1
        certificado = _relacion(s, 'certificado')
        f['certificados_entregados'] += bool(certificado and certificado.enviado_el)
    for f in filas.values():
        f['porcentaje_cumplimiento'] = round(100 * f['concluidos'] / f['beneficiarios'], 1) if f['beneficiarios'] else 0
    return sorted(filas.values(), key=lambda f: (-f['ejercicio'], f['programa']))


# ---------- HU-5.4-01 y HU-5.5-01 · Certificado de graduación ----------

class Certificado(models.Model):
    """Certificado de graduación. Se genera (HU-5.4-01) con la plantilla del frontend a partir del cierre
    CONCLUIDO; se formaliza con las firmas y el PDF firmado, y se envía por correo a la persona dentro del
    plazo (HU-5.5-01). El número sale del folio de proyecto: CG-MFS-2026-P001."""

    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, primary_key=True, related_name='certificado')
    numero = models.CharField(max_length=40, unique=True, editable=False)
    generado_el = models.DateField(default=timezone.localdate, editable=False)
    # HU-5.5-01
    firmantes = models.TextField(blank=True, help_text='Quienes firman, uno por renglón: "Nombre · Cargo".')
    firmado_el = models.DateField(null=True, blank=True)
    archivo_firmado = models.FileField(upload_to='cierre/certificados/%Y/', blank=True)
    enviado_el = models.DateField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-generado_el']
        verbose_name = 'certificado de graduación'
        verbose_name_plural = 'certificados de graduación'

    def __str__(self):
        return self.numero

    @property
    def fecha_limite_entrega(self):
        return sumar_dias_habiles(self.generado_el, PLAZO_ENTREGA_CERTIFICADO)

    @property
    def formalizado(self):
        return bool(self.firmado_el and self.archivo_firmado)

    @property
    def estado(self):
        if self.enviado_el:
            return 'ENTREGADO'
        if timezone.localdate() > self.fecha_limite_entrega:
            return 'VENCIDO'
        return 'FORMALIZADO' if self.formalizado else 'GENERADO'

    def clean(self):
        if not self.solicitud_id:
            return
        cierre = Cierre.objects.filter(solicitud_id=self.solicitud_id).first()
        if cierre is None or cierre.resultado != Cierre.Resultado.CONCLUIDO:
            raise ValidationError('El certificado se genera cuando el expediente se cerró como concluido (HU-5.1-01).')
        if self.enviado_el:
            raise ValidationError('El certificado ya se entregó; no se modifica.')
        if self.firmado_el is None and not self.archivo_firmado:
            return  # recién generado: todavía no se formaliza
        errores = {}
        if not [linea for linea in self.firmantes.splitlines() if linea.strip()]:
            errores['firmantes'] = 'Escribe quiénes firman el certificado (uno por renglón).'
        if not self.firmado_el:
            errores['firmado_el'] = 'Captura la fecha de firma.'
        elif self.firmado_el > timezone.localdate():
            errores['firmado_el'] = 'La fecha de firma no puede ser posterior a hoy.'
        elif self.firmado_el < self.generado_el:
            errores['firmado_el'] = f'La firma no puede ser anterior a la generación del certificado ({self.generado_el:%d/%m/%Y}).'
        if not self.archivo_firmado:
            errores['archivo_firmado'] = 'Adjunta el certificado firmado (PDF).'
        elif not es_pdf(self.archivo_firmado):
            errores['archivo_firmado'] = 'El certificado firmado debe ser un PDF.'
        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = f'CG-{self.solicitud.folio_proyecto}'
        super().save(*args, **kwargs)

