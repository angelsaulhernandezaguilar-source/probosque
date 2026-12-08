# Historias de usuario frente a Plantaciones Sustentables

Base: las 28 historias del equipo (`docs/analisis/Historias_de_usuario.pdf`, de HU-1.1-01 a HU-5.5-01) y la tabla
de **38 necesidades** de Plantaciones Sustentables (9 actores), hecha con las RO PS 2026.

**Conclusión:** las 28 historias sí cubren el trámite de Plantaciones de principio a fin. No hace falta ninguna
historia nueva; lo que faltaba eran reglas del programa dentro de historias que ya existían. Hay cuatro puntos
donde la historia general no coincide del todo con las RO de Plantaciones.

## 1. Diferencias entre las historias y las RO de Plantaciones

| HU | Qué dice la historia | Qué dicen las RO PS | Cómo queda |
|---|---|---|---|
| HU-3.1-01 Reportes de cumplimiento | Reportes periódicos | No piden reportes mensuales: la persona solo avisa "por cualquier medio" que terminó (7.2, criterios generales 5 y 7) | En Plantaciones basta el **informe final**, que funciona como aviso de término |
| HU-4.1-02 Soportes de la solicitud de cheque | La integra el Departamento de Servicios Ambientales | La solicitud de pago la genera el Área responsable del Programa (Dirección de Restauración y Fomento Forestal) con el oficio de la Delegación (10.1 k y n) | Se usa la misma pantalla y el mismo rol; cambia solo el nombre del área |
| HU-5.4-01 y HU-5.5-01 Certificado de graduación | Generar, firmar y entregar un certificado | La graduación es "dar por concluido" el apoyo cuando se cumplió el contrato o su ajuste (8.2). No prevén certificado | No aplican a Plantaciones (misma conclusión que Restauración) |
| HU-2.3-01 Dictamen técnico | Lo emite el Área Técnica | Lo emite el Área responsable del Programa, y el técnico de la Delegación solo hace el diagnóstico de campo (10.1 f; observación del profesor) | Pendiente: hoy el dictamen técnico solo está para Manejo Forestal |

## 2. Las 38 necesidades y su historia

✅ cubierta · 🆕 cubierta con lo de esta rama · 🟡 a medias · ⏳ llega con otra rama del equipo · ❌ sin cubrir

| # | Actor | Necesidad | HU | Estado |
|---|---|---|---|---|
| 1 | Dirección General | Publicar convocatoria y RO | HU-1.1-01 | ✅ |
| 2 | Dirección General | Conocer la situación del programa | HU-5.1-01 | ⏳ módulo 5 (informe estadístico) |
| 3 | Solicitante | Entregar la solicitud única con documentos | HU-1.2-01 | 🆕 ahora valida concepto y superficie |
| 4 | Solicitante | Saber qué falta y subsanar en 5 días hábiles | HU-2.1-01 | ✅ |
| 5 | Solicitante | Consultar estatus y listados | HU-2.6-01 | ✅ estatus con folio y lista oficial pública (sin datos personales) |
| 6 | Solicitante | Recibir vale y recoger la planta (30 días, carta compromiso) | HU-3.3-01 | 🆕 con tope de planta |
| 7 | Solicitante | Firmar contrato y registrar CLABE | HU-2.8-01, HU-2.9-01 | 🟡 falta controlar los 10 días hábiles |
| 8 | Solicitante | Avisar la conclusión antes de fin de septiembre | HU-3.1-01, HU-2.8-01 | 🆕 informe final y tope de septiembre |
| 9 | Solicitante | Pedir su salida del Listado de Incumplidas | HU-4.2-01 | ❌ el bloqueo solo se quita en el admin |
| 10 | Delegación | Recibir, cotejar y asignar folio | HU-1.2-02, HU-2.1-01 | ✅ |
| 11 | Delegación | Programar la visita técnica | HU-2.2-01 | ⏳ la visita de campo existe solo para Restauración; falta abrirla a Plantaciones |
| 12 | Delegación | Remitir el expediente completo | HU-2.1-01 | ✅ al aceptar el cotejo pasa a dictamen |
| 13 | Delegación | Notificar el resultado | HU-2.6-01 | 🟡 correo de alta; falta la notificación a los no factibles |
| 14 | Delegación | Recabar la firma y controlar el plazo | HU-2.8-01 | 🟡 falta controlar los 10 días hábiles |
| 15 | Delegación | Enviar el formato de verificación final | HU-3.2-01 | 🆕 FO-PB-509-A con porcentaje de ejecución |
| 16 | Técnico de campo | Levantar el polígono y el diagnóstico | HU-1.3-01, HU-2.2-01 | 🟡 polígono sí; el diagnóstico de campo solo existe para Restauración |
| 17 | Técnico de campo | Verificar la ejecución y calcular el porcentaje | HU-3.2-01 | 🆕 |
| 18 | Unidad Jurídica | Revisar legalidad y el Listado de Incumplidas | HU-2.4-01 | 🟡 el bloqueo impide registrar; falta la lista de causales |
| 19 | Unidad Jurídica | Emitir el dictamen jurídico | HU-2.4-01 | ✅ |
| 20 | Unidad Jurídica | Validar la plantilla del contrato | HU-2.7-01 | ✅ cláusulas de Plantaciones en `clausulasContrato.js` |
| 21 | Unidad Jurídica | Dar seguimiento al reintegro | HU-4.2-01 | ✅ |
| 22 | Área responsable | Validar el polígono en el SIG y emitir el dictamen técnico | HU-2.2-01, HU-2.3-01 | ❌ pendiente para Plantaciones |
| 23 | Área responsable | Integrar dictámenes y listado preliminar | HU-2.5-01 | 🟡 hoy solo con el dictamen jurídico |
| 24 | Área responsable | Calcular el puntaje de priorización | HU-2.5-01 | ⏳ rama del módulo 5 |
| 25 | Área responsable | Calcular el monto y la planta | HU-2.5-01, HU-3.3-01 | 🆕 |
| 26 | Área responsable | Elaborar los contratos | HU-2.7-01 | ✅ |
| 27 | Área responsable | Solicitar la segunda ministración proporcional | HU-4.1-02 | 🆕 |
| 28 | Área responsable | Administrar el Listado de Incumplidas | HU-4.2-01 | 🟡 existe el bloqueo, no la pantalla del listado |
| 29 | Comité | Ver el techo presupuestal y la lista de espera | HU-2.5-01 | ✅ |
| 30 | Comité | Aprobar los listados | HU-2.5-01 | ✅ |
| 31 | Comité | Reasignar recursos a la lista de espera | HU-2.5-01 | 🟡 solo reabriendo el listado |
| 32 | Comité | Resolver la salida del Listado de Incumplidas | HU-4.2-01 | ❌ |
| 33 | Finanzas | Validar la CLABE | HU-2.9-01 | ✅ |
| 34 | Finanzas | Dispersar la primera ministración (70%) | HU-4.1-01 a HU-4.1-03 | ✅ |
| 35 | Finanzas | Dispersar la segunda (30% o proporcional) | HU-4.1-03 | 🆕 paga el monto ajustado |
| 36 | Finanzas | Registrar los reintegros | HU-4.2-01 | 🟡 se notifica, no se registra la devolución |
| 37 | Vivero | Inventario por especie y vales de salida | HU-3.3-01 | 🟡 vales con tope; el inventario no tiene historia |
| 38 | Vivero | Registrar la entrega y el plazo | HU-3.3-01 | ✅ |

Resumen: 14 ya cubiertas, 8 cubiertas con esta rama, 10 a medias, 3 que llegan con otras ramas y 3 sin cubrir.

El recorrido completo se comprueba con `python manage.py escenario_plantaciones` (ver la sección 4 del
[README](README.md)).

El estado de las necesidades que no toca esta rama se tomó del `CLAUDE.md` del repositorio y de las ramas abiertas
del equipo; conviene confirmarlo con quien llevó cada módulo.
