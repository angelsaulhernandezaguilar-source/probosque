import csv

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from registro.models import Programa, Solicitud

from .models import (
    MIEMBROS_COMITE, PRESIDENCIA, CierreExpediente, RevisionComite, VerificacionFinal, cerrar_expediente,
    motivo_sin_cierre, registrar_verificacion, repartir_cola,
)
from .serializers import RegistrarVerificacionSerializer, VerificacionFinalSerializer, guia_de


def _solicitud(pk):
    try:
        return Solicitud.objects.select_related('convocatoria__programa').get(pk=pk)
    except (Solicitud.DoesNotExist, ValueError, TypeError):
        raise ValidationError({'solicitud': ['No existe esa solicitud.']})


class VerificacionFinalViewSet(viewsets.ViewSet):
    """HU-5.2-01 · Verificación técnica final en campo (Delegación Regional, Restauración).
      GET  /api/verificaciones-finales/?solicitud=<id>
      GET  /api/verificaciones-finales/guia/?solicitud=<id>   → lista de verificación y fechas límite
      POST /api/verificaciones-finales/registrar/  (multipart) → crea o corrige la verificación"""

    def list(self, request):
        verificaciones = VerificacionFinal.objects.select_related('solicitud').prefetch_related('evidencias')
        if request.query_params.get('solicitud'):
            verificaciones = verificaciones.filter(solicitud_id=request.query_params['solicitud'])
        return Response(VerificacionFinalSerializer(verificaciones, many=True, context={'request': request}).data)

    @extend_schema(parameters=[OpenApiParameter('solicitud', int, required=True)], responses=None)
    @action(detail=False, methods=['get'])
    def guia(self, request):
        return Response(guia_de(_solicitud(request.query_params.get('solicitud'))))

    @extend_schema(request={'multipart/form-data': RegistrarVerificacionSerializer}, responses=VerificacionFinalSerializer)
    @action(detail=False, methods=['post'])
    def registrar(self, request):
        datos = RegistrarVerificacionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        d = dict(datos.validated_data)
        solicitud = _solicitud(d.pop('solicitud'))
        d.pop('fotos', None)
        d.setdefault('plantas_establecidas', None)
        d.setdefault('sobrevivencia', None)
        d.setdefault('observaciones', '')
        firmo = d.pop('firmo', False)
        if not isinstance(d['respuestas'], dict):
            raise ValidationError({'respuestas': ['Manda un objeto {clave: true/false}.']})
        try:
            verificacion = registrar_verificacion(solicitud, d, request.FILES.getlist('fotos'), firmo)
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        return Response(VerificacionFinalSerializer(verificacion, context={'request': request}).data)


# ---------- Comité: cola de atención (HU-2.5-01) ----------

def _fila_revision(r):
    s = r.solicitud
    tecnico = next((d for d in s.dictamenes.all() if d.tipo == 'TECNICO'), None)
    miembro = next((m for m in MIEMBROS_COMITE if m['correo'] == r.miembro), {'nombre': r.miembro})
    return {
        'id': r.pk, 'solicitud': s.pk, 'folio': s.folio, 'programa': s.convocatoria.programa.nombre,
        'nombre': ' '.join(filter(None, [s.nombres, s.primer_apellido, s.segundo_apellido])),
        'municipio': s.municipio, 'estado': s.estado,
        'puntaje': float(tecnico.puntaje) if tecnico and tecnico.puntaje is not None else None,
        'monto': (s.apoyo or {}).get('total'),
        'miembro': r.miembro, 'miembro_nombre': miembro['nombre'],
        'asignada_el': r.asignada_el, 'voto': r.voto, 'comentario': r.comentario, 'revisada_el': r.revisada_el,
    }


class ComiteViewSet(viewsets.ViewSet):
    """Cola de atención del Comité: cada integrante revisa los expedientes que le tocaron.
      GET  /api/comite/miembros/              → integrantes con voz y voto y la Presidencia
      GET  /api/comite/cola/?miembro=<correo> → reparte lo nuevo y regresa la cola (sin ?miembro, todas)
      POST /api/comite/cola/<id>/revisar/     → {voto: A_FAVOR | EN_CONTRA, comentario}"""

    @action(detail=False, methods=['get'])
    def miembros(self, request):
        return Response({'miembros': MIEMBROS_COMITE, 'presidencia': PRESIDENCIA})

    @action(detail=False, methods=['get'])
    def cola(self, request):
        repartir_cola()  # lo nuevo se asigna en cuanto alguien abre su cola
        revisiones = RevisionComite.objects.select_related('solicitud__convocatoria__programa').prefetch_related(
            'solicitud__dictamenes')
        if request.query_params.get('miembro'):
            revisiones = revisiones.filter(miembro=request.query_params['miembro'])
        return Response([_fila_revision(r) for r in revisiones])

    @action(detail=False, methods=['post'], url_path=r'cola/(?P<pk>\d+)/revisar')
    def revisar(self, request, pk=None):
        revision = RevisionComite.objects.filter(pk=pk).select_related('solicitud').first()
        if revision is None:
            raise ValidationError({'id': ['No existe esa revisión.']})
        if revision.solicitud.estado != Solicitud.Estado.JURIDICO_FAVORABLE:
            raise ValidationError({'non_field_errors': ['El listado de este expediente ya se aprobó: ya no se vota.']})
        revision.voto = request.data.get('voto', '')
        revision.comentario = request.data.get('comentario', '')
        if revision.voto not in RevisionComite.Voto.values:
            raise ValidationError({'voto': ['Elige "A favor" o "En contra".']})
        try:
            revision.full_clean()
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        revision.revisada_el = timezone.localdate()
        revision.save()
        revision.solicitud.anotar(
            f'{_fila_revision(revision)["miembro_nombre"]} revisó el expediente en el Comité: '
            f'{revision.get_voto_display().lower()}.{" " + revision.comentario if revision.comentario else ""}',
            evento='REVISION_COMITE',
        )
        return Response(_fila_revision(revision))


# ---------- HU-5.1-01 cierre, informes estadísticos y HU-5.3-01 padrón ----------

def _nombre(s):
    return ' '.join(filter(None, [s.nombres, s.primer_apellido, s.segundo_apellido]))


def estadisticas():
    """Por programa: cuántas solicitudes hay en cada estado, beneficiarias, montos aprobados y pagados, cerrados."""
    from finanzas.models import Ministracion
    resultado = []
    for programa in Programa.objects.order_by('nombre'):
        solicitudes = Solicitud.objects.filter(convocatoria__programa=programa)
        por_estado = {e: solicitudes.filter(estado=e).count() for e in Solicitud.Estado.values}
        aprobado = solicitudes.filter(estado=Solicitud.Estado.BENEFICIARIO).aggregate(t=Sum('monto_aprobado'))['t']
        pagado = Ministracion.objects.filter(solicitud__in=solicitudes, estado='PAGADA').aggregate(t=Sum('importe'))['t']
        resultado.append({
            'programa': programa.nombre, 'clave': programa.clave, 'solicitudes': solicitudes.count(),
            'por_estado': por_estado, 'beneficiarias': por_estado.get('BENEFICIARIO', 0),
            'monto_aprobado': float(aprobado or 0), 'monto_pagado': float(pagado or 0),
            'cerrados': CierreExpediente.objects.filter(solicitud__in=solicitudes).count(),
        })
    return resultado


class CierreViewSet(viewsets.ViewSet):
    """HU-5.1-01 y HU-5.3-01 (Presidencia del Comité / Instancia Ejecutora).
      GET  /api/cierres/               → expedientes cerrados con su informe
      GET  /api/cierres/pendientes/    → beneficiarias que faltan por cerrar y qué les falta
      POST /api/cierres/cerrar/        → {solicitud, acuerdo}
      GET  /api/cierres/estadisticas/  → informe estadístico por programa
      GET  /api/cierres/padron/        → CSV para el Padrón Único (solo expedientes concluidos)"""

    def list(self, request):
        return Response([
            {'solicitud': c.solicitud_id, 'folio': c.solicitud.folio, 'folio_proyecto': c.solicitud.folio_proyecto,
             'nombre': _nombre(c.solicitud), 'programa': c.solicitud.convocatoria.programa.nombre,
             'cerrado_el': c.cerrado_el, 'acuerdo': c.acuerdo, 'informe': c.informe}
            for c in CierreExpediente.objects.select_related('solicitud__convocatoria__programa')
        ])

    @action(detail=False, methods=['get'])
    def pendientes(self, request):
        beneficiarias = (Solicitud.objects.filter(estado=Solicitud.Estado.BENEFICIARIO, cierre__isnull=True)
                         .select_related('convocatoria__programa'))
        return Response([
            {'solicitud': s.pk, 'folio': s.folio, 'folio_proyecto': s.folio_proyecto, 'nombre': _nombre(s),
             'programa': s.convocatoria.programa.nombre, 'bloqueo': motivo_sin_cierre(s)}
            for s in beneficiarias
        ])

    @action(detail=False, methods=['post'])
    def cerrar(self, request):
        s = _solicitud(request.data.get('solicitud'))
        try:
            cierre = cerrar_expediente(s, request.data.get('acuerdo', ''))
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        return Response({'solicitud': s.pk, 'cerrado_el': cierre.cerrado_el, 'acuerdo': cierre.acuerdo,
                         'informe': cierre.informe})

    @action(detail=False, methods=['get'])
    def estadisticas(self, request):
        return Response(estadisticas())

    @action(detail=False, methods=['get'])
    def padron(self, request):
        """CSV con las columnas que pide el Padrón Único (formato institucional por definir con la Secretaría)."""
        respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
        respuesta['Content-Disposition'] = 'attachment; filename="padron_beneficiarios.csv"'
        respuesta.write('﻿')  # BOM: Excel abre bien los acentos
        escritor = csv.writer(respuesta)
        escritor.writerow(['Programa', 'Ejercicio', 'Folio de proyecto', 'Nombre', 'Municipio', 'Delegación',
                           'Monto aprobado', 'Monto pagado', 'Fecha de cierre', 'Acuerdo'])
        for c in CierreExpediente.objects.select_related('solicitud__convocatoria__programa').order_by('cerrado_el'):
            s = c.solicitud
            escritor.writerow([s.convocatoria.programa.nombre, s.convocatoria.ejercicio, s.folio_proyecto, _nombre(s),
                               s.municipio, s.delegacion, c.informe.get('monto_aprobado'),
                               c.informe.get('total_pagado'), c.cerrado_el.isoformat(), c.acuerdo])
        return respuesta


# ---------- HU-2.6-01 · Lista oficial pública (sin datos personales) ----------

class PublicoViewSet(viewsets.ViewSet):
    """GET /api/publico/resultados/ · Lista oficial de solicitudes aprobadas (RO 9.4.3 b: se publica en las
    Delegaciones y en la página de PROBOSQUE). Solo datos públicos: folio de proyecto, programa, municipio y
    monto. Sin nombres, CURP, correo, teléfono ni CLABE (distinción entre información pública y privada)."""

    @action(detail=False, methods=['get'])
    def resultados(self, request):
        aprobadas = (Solicitud.objects.filter(estado=Solicitud.Estado.BENEFICIARIO)
                     .select_related('convocatoria__programa').order_by('convocatoria__programa__nombre', 'folio_proyecto'))
        return Response([
            {'folio_proyecto': s.folio_proyecto, 'programa': s.convocatoria.programa.nombre,
             'clave': s.convocatoria.programa.clave, 'ejercicio': s.convocatoria.ejercicio,
             'municipio': s.municipio, 'delegacion': s.delegacion, 'monto': float(s.monto_aprobado or 0)}
            for s in aprobadas
        ])
