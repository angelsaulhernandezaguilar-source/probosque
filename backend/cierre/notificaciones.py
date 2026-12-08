"""Correo del módulo 5: entrega del certificado de graduación (HU-5.5-01).
Sin EMAIL_HOST se imprime en la consola (docker compose logs backend), igual que los de los otros módulos."""
import logging

from django.conf import settings
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)


def enviar_certificado(certificado):
    """Manda el certificado firmado (PDF adjunto) a la persona beneficiaria. Aquí el correo ES la entrega:
    regresa False si no salió y la vista no lo marca como entregado."""
    s = certificado.solicitud
    mensaje = (
        f'Estimada persona beneficiaria ({s.nombres} {s.primer_apellido}):\n\n'
        f'PROBOSQUE le felicita por concluir satisfactoriamente el programa {s.convocatoria.programa.nombre} '
        f'(folio de proyecto {s.folio_proyecto}).\n\n'
        f'Adjuntamos su certificado de graduación {certificado.numero}, firmado el {certificado.firmado_el:%d/%m/%Y}. '
        f'Consérvelo: acredita la conclusión del apoyo.\n\n'
        f'Este correo se generó automáticamente; no lo responda.'
    )
    try:
        correo = EmailMessage(f'PROBOSQUE · Certificado de graduación · {s.folio_proyecto}', mensaje,
                              settings.DEFAULT_FROM_EMAIL, [s.correo])
        with certificado.archivo_firmado.open('rb') as pdf:
            correo.attach(f'{certificado.numero}.pdf', pdf.read(), 'application/pdf')
        correo.send()
        return True
    except Exception:  # SMTP caído, credenciales mal, sin internet...
        logger.exception('No se pudo enviar el certificado de %s', s.folio)
        return False
