from __future__ import annotations

DOCUMENTS = {
 "POL-01": {"title": "Política de escalado", "text": "Cualquier sospecha de fraude, reclamación legal o solicitud de modificación de datos de pago debe pasar a un agente humano. El asistente puede recoger el motivo, pero no decidir ni ejecutar cambios."},
 "SUP-02": {"title": "Operación de soporte", "text": "El soporte está disponible de lunes a viernes de 09:00 a 18:00. Fuera de ese horario se registran solicitudes para revisión posterior. Los clientes deben disponer de una opción de contacto humano. La zona horaria no se ha especificado."},
 "RET-03": {"title": "Devoluciones", "text": "La solicitud se admite dentro de 30 días desde la entrega cuando el producto cumple las condiciones publicadas. Los productos personalizados requieren revisión humana."},
 "SYS-04": {"title": "Sistemas existentes", "text": "Existe un portal web, un sistema de tickets con API de lectura y creación y un servicio de pedidos de solo lectura. No hay documentación sobre autenticación, límites de API ni disponibilidad."},
 "MET-05": {"title": "Métricas de septiembre de 2026", "text": "Se registraron 1.000 tickets: 400 de estado de pedido, 250 de devoluciones y 350 de otras categorías. El tiempo medio de primera respuesta fue 12 horas. Son datos de ejemplo."},
}

# Additional sample documents for retrieval evaluation, not real business policies.
DOCUMENTS.update({
 "ACC-06": {"title": "Acceso a cuentas", "text": "Para recuperar el acceso a una cuenta, el cliente puede iniciar la recuperación en el portal. El equipo de soporte no solicita contraseñas por chat ni correo y deriva incidencias de identidad a una persona autorizada."},
 "PRV-07": {"title": "Privacidad en atención", "text": "En las comunicaciones de soporte se evita registrar contraseñas, números completos de tarjeta y datos innecesarios. Los registros se conservan según una política de retención que debe definir el responsable de datos."},
 "ENT-08": {"title": "Información de entregas", "text": "El estado de un envío se consulta en el portal autenticado. Los plazos de entrega dependen del servicio y la ubicación; el equipo no dispone en este documento de tiempos de transporte garantizados."},
 "CAL-09": {"title": "Calidad de respuestas", "text": "Las respuestas automatizadas deben revisarse con muestras periódicas por el equipo de soporte. Cuando una respuesta no tenga respaldo en documentación disponible debe ofrecerse la opción de ayuda humana."},
 "MON-10": {"title": "Medición del soporte", "text": "Para evaluar una mejora se comparan volumen de consultas, tiempo de primera respuesta, tiempo de resolución y satisfacción. Las definiciones, la línea base y los objetivos deben acordarse antes de medir impacto."}
})

