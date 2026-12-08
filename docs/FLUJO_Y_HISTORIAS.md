# Restauración Hidrológico-Forestal: flujo, reglas de operación y concordancia con las historias de usuario

Este documento sirve para revisar el sistema contra `docs/analisis/Historias_de_usuario.pdf`.
Dice **qué hace cada rol**, **qué regla de las RO se convirtió en validación** y, para cada historia,
**si está completa, a medias o pendiente**, con la pantalla y la ruta de la API donde se ve.

Alcance: **solo Restauración Hidrológico-Forestal (RHF)**. Guardabosques lo trabaja otro integrante del equipo.
La lista depurada de historias (cuáles se quitaron, la nueva HU-2.2-02 y sus criterios de aceptación) está en
`docs/restauracion/HISTORIAS_RHF.md`.
La bitácora de todo lo que se agregó y cambió está en `docs/restauracion/CAMBIOS_RHF.md`.

---

## 1. Flujo de principio a fin

| # | Paso | Quién | Pantalla (React) | API | HU |
|---|---|---|---|---|---|
| 1 | Publica la convocatoria con sus RO | Dirección General | Publicar | `/api/convocatorias/` | 1.1-01 |
| 2 | Consulta convocatorias y requisitos | Público | Convocatorias | `/api/convocatorias/` | 1.1-02 |
| 3 | Registra la solicitud, documentos y polígono | Solicitante | Registro | `/api/solicitudes/`, `/api/documentos/` | 1.2-01, 1.3-01 |
| 3b | Captura la solicitud de quien llega en persona (`origen = VENTANILLA`) | Ventanilla (Delegación) | Recepción → Registrar en ventanilla | `/api/solicitudes/` | 1.2-02 |
| 4 | Coteja y acepta o pide subsanar | Ventanilla (Delegación) | Recepción | `/api/expedientes/<id>/aceptar/`, `/rechazar/` | 2.1-01 |
| 5 | Visita de campo: poligonal medida, cobertura, hectáreas aptas, lista Sí/No, fotos y desviaciones | Técnico de campo | Visitas de campo | `/api/diagnosticos/registrar/` | 2.2-02 |
| 5b | Cruce con capas del SIG (áreas elegibles, Bosque de Agua, ANP, zonas críticas) y sobreposiciones | Sistema (PostGIS) | Visitas de campo, Dictamen técnico | `/api/diagnosticos/guia/` | 2.2-01 |
| 6 | Dictamen técnico con puntaje por criterio | Área Técnica | Dictamen técnico | `/api/dictamenes/` | 2.3-01 |
| 7 | Dictamen jurídico | Unidad Jurídica | Dictámenes | `/api/dictamenes/` | 2.4-01 |
| 8 | ~~Cola de votos por integrante~~ (se quitó: las HU no piden vocales; ver la nota del Comité abajo) | — | — | — | 2.5-01 |
| 9 | Listado con puntaje, desempate por fecha y hora, techo presupuestal y monto de las RO | Comité | Listados | `/api/listados/aprobar/` | 2.5-01 |
| 10 | Lista oficial pública (sin datos personales) y resultado en el portal de cada quien | Público / solicitante | Lista oficial, Mis solicitudes | `/api/publico/resultados/` | 2.6-01 |
| 11 | Genera y valida el contrato | Unidad Jurídica | Contratos | `/api/contratos/generar/`, `/validar/` | 2.7-01 |
| 12 | Envía el contrato al beneficiario | Comité | Contratos de adhesión | `/api/expedientes/<id>/enviar-contrato/` | 2.7-01 |
| 13 | Firma con un botón ("He leído y acepto") → fecha, hora y huella SHA-256; se guarda el PDF | Beneficiario | Mis solicitudes | `/api/firmas-contrato/mia/` | 2.8-01 |
| 14 | Captura su CLABE | Beneficiario | Mis solicitudes | `/api/cuentas-bancarias/mia/` | 2.9-01 |
| 15 | Formaliza (toma la fecha de la firma) y fija la fecha límite de obligaciones | Comité | Formalización | `/api/formalizaciones/registrar/` | 2.8-01 |
| 16 | Reporte mensual con formato simple: llena campos y el sistema genera el PDF | Beneficiario | Mis solicitudes | `/api/reportes/mios/` | 3.1-01 |
| 17 | Inspecciones (campo o gabinete) | Área Técnica | Seguimiento | `/api/inspecciones/` | 3.2-01 |
| 18 | Vale y entrega de planta | Viveros | Entrega de planta | `/api/vales-planta/` | 3.3-01 |
| 19 | Esquema de ministraciones según las RO | Comité | Ministraciones | `/api/ministraciones/asignar/` | 4.1-01 |
| 20 | Soportes y turno (solicitud de cheque y recibo se generan en PDF) | Servicios Ambientales | Solicitudes de cheque | `/api/ministraciones/<id>/soportes/`, `/turnar/` | 4.1-02 |
| 21 | Pago con comprobante | Finanzas | Pagos, **Nómina** | `/api/ministraciones/<id>/pagar/` | 4.1-03 |
| 22 | Aviso de pago disponible (uno o "Avisar a todos") con el comprobante a la vista | Ventanilla | Pagos disponibles | `/api/ministraciones/<id>/notificar/` | 4.1-04 |
| 23 | Reintegros y bloqueo | Unidad Jurídica / beneficiario | Reintegros, Mis solicitudes | `/api/reintegros/` | 4.2-01, 4.2-02 |
| 24 | Verificación técnica final y **firma electrónica del acta** (huella SHA-256) | Técnico de campo | Verificación final | ⏸ En espera del módulo 5 | 5.2-01 |
| 25 | Cierre del expediente, informe final e informe estadístico | Presidencia del Comité | Cierre | ⏸ En espera del módulo 5 | 5.1-01 |
| 26 | Exportar el padrón de quienes concluyeron | Presidencia del Comité | Cierre → Cerrados | ⏸ En espera del módulo 5 | 5.3-01 |

**Todo lo generado se revisa en un solo lugar:** `/#/expediente/<folio>` es el expediente como una carpeta
con pestañas (Solicitud, Dictámenes, Contrato, Pagos, Seguimiento e Historial). Cada documento,
comprobante, foto, reporte y firma tiene su enlace ahí. Se llega desde el menú **Expedientes**, que tienen todos los
roles que le agregan algo (menos el beneficiario y la Presidencia), y se actualiza cada vez que se abre.

---

## 2. Reglas de operación convertidas en validaciones

| Regla | Dónde se valida | Qué pasa si no se cumple |
|---|---|---|
| Solo se registra con la convocatoria abierta | `Solicitud.clean()` | 400 con las fechas del periodo |
| CLABE de 18 dígitos con dígito de control (N22) | `clabe_valida()` | 400 |
| Subsanar faltantes en 5 días hábiles (RO RHF) | `Solicitud.limite_subsanacion` | Se bloquea el reenvío |
| Dictaminación técnica y jurídica (RO RHF 10.1 f y b) | `dictamenes_requeridos()` | Sin los dos no es factible |
| Un dictamen desfavorable → no factible; todos favorables → factible | `aprobacion.models` | Cambio de estado automático |
| Polígonos que se enciman con otra solicitud vigente (RO RHF 8.1.9 b) | PostGIS `__intersects` | El dictamen técnico no puede ser favorable |
| Restauración Integral modalidad uno dentro de las áreas elegibles (RO RHF 8.1.2 i) | `en_area_elegible()` con la capa `ZonaEspecial` | El criterio de priorización queda en "No" |
| El acta de verificación final lleva la firma del técnico (HU-5.2-01) | `registrar_verificacion(firmo=True)` | 400 "Marca Firmo el acta" |
| Monto del listado igual al de la tabla de las RO (RO RHF 7.2) | `ListadoViewSet.aprobar` | 400 |
| Empate de puntaje → primero quien llegó antes (fecha **y hora**) | `ordenCronologico()` y `Solicitud.recibida_en` | El listado muestra "Desempate" |
| El listado no se aprueba con revisiones del Comité pendientes | `pendientes_de_revision()` | 400 "Faltan revisiones del Comité" |
| La firma exige contrato enviado; no se firma dos veces | `firmar_contrato()` | 400 |
| Ministraciones en orden; la anterior pagada; soportes completos; la segunda pide la verificación final (RO RHF 7.2) | `Ministracion.revisar_turno()` | 400 con lo que falta |
| Pago = importe de la ministración, con comprobante | `Ministracion.clean()` | 400 |
| Cierre solo con todo pagado y la evaluación/verificación final que cumple (RO 8.2) | `motivo_sin_cierre()` | La pantalla dice qué falta |
| La lista pública no lleva nombres, correos, CURP ni CLABE | `PublicoViewSet.resultados` | (prueba automática) |

---

## 3. Concordancia historia por historia

✅ completa · 🟡 a medias (se dice qué falta) · 🗑️ se quitó de la lista de Restauración

| HU | Estado | Dónde se ve | Qué falta |
|---|---|---|---|
| 1.1-01 Emisión y publicación de convocatorias | ✅ | Publicar | |
| 1.1-02 Consulta de convocatorias y requisitos | ✅ | Convocatorias | |
| 1.2-01 Integración de la solicitud y documentación | ✅ | Registro, Mi estatus | |
| 1.2-02 Registro de solicitudes en ventanilla | ✅ | Recepción → Registrar en ventanilla (mismo formulario; queda `origen = VENTANILLA` en el historial) | |
| 1.3-01 Carga de información geográfica | ✅ | Registro (KML, KMZ, GeoJSON, Shapefile) | |
| 2.1-01 Recepción y validación de expedientes | ✅ | Recepción | |
| 2.2-01 Visita técnica y evaluación espacial | ✅ | Visitas de campo y Dictamen técnico: mapa con el predio y las zonas que toca, hectáreas encimadas | Las capas oficiales no las tenemos: se cargan con `cargar_zonas`; la de ejemplo es **ficticia** |
| **2.2-02 Diagnóstico técnico en campo (nueva)** | ✅ | Visitas de campo (técnico de campo): dos capas, coincidencia %, lista Sí/No, fotos, desviaciones, PDF | |
| 2.3-01 Dictamen técnico | ✅ | Dictamen técnico | |
| 2.4-01 Dictamen jurídico | ✅ | Dictámenes | |
| 2.5-01 Consolidación y aprobación de listados | ✅ | Listados (Secretaría Técnica); Resultados (Presidencia) | |
| 2.6-01 Publicación y notificación de resultados | ✅ | Lista oficial (pública) y Mis solicitudes | |
| 2.7-01 Estructuración y validación de contratos | ✅ | Contratos, Contratos de adhesión | |
| 2.8-01 Formalización de contratos y fechas | ✅ | Firma con botón (beneficiario) + Formalización | La firma es "electrónica simple" (botón + huella); no es e.firma del SAT |
| 2.9-01 Recepción de datos bancarios | ✅ | Mis solicitudes | |
| 3.1-01 Reportes de cumplimiento | ✅ | Mis solicitudes (formato simple que genera el PDF) | |
| 3.2-01 Seguimiento e inspecciones | ✅ | Seguimiento | |
| 3.3-01 Vale y entrega de planta | ✅ | Entrega de planta | |
| 4.1-01 Gestión de ministraciones | ✅ | Ministraciones, Nómina | |
| 4.1-02 Soportes de la solicitud de cheque | ✅ | Solicitudes de cheque | |
| 4.1-03 Emisión de cheques o depósitos | ✅ | Pagos, Nómina | |
| 4.1-04 Notificación de pago disponible | ✅ | Pagos disponibles | |
| 4.2-01 Gestión y notificación de reintegros | ✅ | Reintegros | Registrar que ya se devolvió (hoy se quita el bloqueo en el admin) |
| 4.2-02 Consulta del requerimiento de reintegro | ✅ | Mis solicitudes | |
| 5.1-01 Cierre de expediente e informe final | ⏸ | | ⏸ **En espera del módulo 5** (se quitó para no chocar con la rama del compañero; ver [PENDIENTE_MODULO5.md](restauracion/PENDIENTE_MODULO5.md)) |
| 5.2-01 Verificación técnica final | ⏸ | | ⏸ **En espera del módulo 5** (se quitó para no chocar con la rama del compañero; ver [PENDIENTE_MODULO5.md](restauracion/PENDIENTE_MODULO5.md)) |
| 5.3-01 Envío de datos al Padrón Único | ⏸ | | ⏸ **En espera del módulo 5** (se quitó para no chocar con la rama del compañero; ver [PENDIENTE_MODULO5.md](restauracion/PENDIENTE_MODULO5.md)) |
| 5.4-01 Certificado de graduación | 🗑️ | | Las RO de Restauración no prevén certificado de graduación |
| 5.5-01 Formalización y distribución del certificado | 🗑️ | | Depende de la 5.4-01 |

**Fuera de alcance (decisión del equipo):** N10, protección de datos personales. La API sigue abierta;
el personal entra con cuentas de demostración.

---

## 4. Cómo comprobarlo

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py cargar_zonas /docs/pruebas/zonas_ficticias.geojson --reemplazar
docker compose exec backend python manage.py escenario_completo
```

- `cargar_zonas` carga la capa de ejemplo `docs/pruebas/zonas_ficticias.geojson`. **Es ficticia**: cuatro
  rectángulos cerca de Amecameca (un Bosque de Agua, un área elegible, una ANP y una zona crítica) para probar el
  cruce. Con las capas oficiales se usa el mismo comando (`--tipo ANP` si el archivo no trae la propiedad `tipo`).
- `escenario_completo` lleva un expediente de Restauración de principio a fin por la API (registro → cotejo →
  visita de campo → dictámenes → listado → contrato → firma → CLABE → formalización → reporte →
  ministraciones; la verificación final y el cierre esperan al módulo 5). Si una regla detiene un paso, dice cuál y por qué.
- `estadisticas` se quitó junto con el módulo 5 (ver `docs/restauracion/PENDIENTE_MODULO5.md`).

**Cuentas** (contraseña `probosque2026`): `delegacion.amecameca@` (ventanilla), `campo.amecameca@` (técnico de
campo), `tecnico@`, `juridico@`, `comite@`, `presidente@probosque.test`.

**Comité.** Las historias de usuario solo nombran a la Instancia Ejecutora / Comité y a su Secretaría Técnica, así
que el Comité tiene dos cuentas: `comite@` (Secretaría Técnica: arma y aprueba el listado, contratos y
ministraciones) y `presidente@` (consulta resultados, beneficiarios y nómina). Se quitó la cola de votos por
integrante y las cuentas de vocales: el listado se aprueba en cuanto hay dictamen jurídico favorable.
