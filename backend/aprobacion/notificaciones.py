"""Correos al solicitante: aviso de faltantes de la ventanilla (HU-2.1-01) y contrato de adhesión (HU-2.7-01)."""
import logging

from django.conf import settings
from django.core.mail import EmailMessage, send_mail

logger = logging.getLogger(__name__)


def avisar_faltantes(solicitud, faltantes):
    """Manda al correo del solicitante la lista de documentos faltantes o incorrectos y su plazo.
    Regresa True si se envió. Si el servidor de correo falla, la subsanación ya quedó guardada:
    solo se registra el error y se regresa False para que la ventanilla avise por otro medio."""
    asunto = f'PROBOSQUE · Solicitud {solicitud.folio}: documentación por corregir'
    mensaje = (
        f'Estimada persona solicitante ({solicitud.nombres} {solicitud.primer_apellido}):\n\n'
        f'La Delegación Regional Forestal {solicitud.delegacion} revisó su solicitud {solicitud.folio} '
        f'y encontró los siguientes documentos faltantes o incorrectos:\n\n'
        f'{faltantes}\n\n'
        f'Tiene hasta el {solicitud.limite_subsanacion:%d/%m/%Y} para entregarlos corregidos. '
        f'Puede hacerlo desde la sección "Mi estatus" del portal con su folio.\n\n'
        f'Si no se subsana en el plazo, la solicitud no podrá continuar.\n\n'
        f'Este correo se generó automáticamente; no lo responda.'
    )
    try:
        send_mail(asunto, mensaje, settings.DEFAULT_FROM_EMAIL, [solicitud.correo])
        return True
    except Exception:  # SMTP caído, credenciales mal, sin internet...
        logger.exception('No se pudo enviar el aviso de faltantes de %s', solicitud.folio)
        return False


def enviar_contrato(solicitud, contrato_pdf, numero, folio_proyecto):
    """HU-2.7-01: manda al beneficiario su contrato de adhesión (PDF adjunto) y le notifica que ya
    forma parte del programa. A diferencia del aviso de faltantes, aquí el correo ES la acción:
    si falla, el error sube a la vista y no se anota nada en el historial."""
    programa = solicitud.convocatoria.programa.nombre
    ejercicio = solicitud.convocatoria.ejercicio
    asunto = f'PROBOSQUE · Ya forma parte del programa {programa} · Contrato {numero}'
    mensaje = (
        f'Estimada persona beneficiaria ({solicitud.nombres} {solicitud.primer_apellido}):\n\n'
        f'Le informamos que su solicitud {solicitud.folio} fue aprobada por el Comité en el listado definitivo, '
        f'por lo que a partir de ahora forma parte del programa {programa}, ejercicio fiscal {ejercicio}, '
        f'como persona beneficiaria.\n\n'
        f'Folio de proyecto: {folio_proyecto}\n'
        f'Número de contrato: {numero}\n\n'
        f'Adjuntamos su Contrato de Adhesión. Conforme al numeral 8.1.7 de las Reglas de Operación, debe '
        f'suscribirlo en tiempo y forma, dentro de los plazos que establece la Convocatoria. Para firmarlo, '
        f'acuda con una identificación oficial a la Delegación Regional Forestal {solicitud.delegacion}.\n\n'
        f'El apoyo se entrega en ministraciones después de la firma del contrato y conforme a la '
        f'disponibilidad presupuestal de PROBOSQUE.\n\n'
        f'Este correo se generó automáticamente; no lo responda.'
    )
    correo = EmailMessage(asunto, mensaje, settings.DEFAULT_FROM_EMAIL, [solicitud.correo])
    correo.attach(f'Contrato_{numero}.pdf', contrato_pdf.read(), 'application/pdf')
    correo.send()  # si el servidor de correo falla, lanza la excepción
