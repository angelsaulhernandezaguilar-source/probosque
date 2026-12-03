"""Correos al solicitante. Por ahora solo el aviso de faltantes de la ventanilla (HU-2.1-01)."""
import logging

from django.conf import settings
from django.core.mail import send_mail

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
