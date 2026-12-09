# Historias de usuario de Restauración Hidrológico-Forestal (lista depurada)

Base: `docs/analisis/Historias_de_usuario.pdf` (formato "Como … deseo … considerando … para …").
Alcance: **solo Restauración Hidrológico-Forestal (RHF)**, RO publicadas el 27 de enero de 2026. Guardabosques lo
trabaja otro integrante del equipo y no se toca aquí.

Cambios respecto al PDF:

| Cambio | HU | Motivo |
|---|---|---|
| 🗑️ Se quita | HU-5.4-01 Generación del certificado de graduación | La RO RHF 8.2 define la graduación como "dar por concluido" el apoyo cuando se cumplió el contrato o su ajuste. No prevé ningún certificado. La conclusión ya queda registrada en el cierre (HU-5.1-01) y en el padrón (HU-5.3-01) |
| 🗑️ Se quita | HU-5.5-01 Formalización y distribución del certificado | Depende de la 5.4-01. Además, las RO no fijan firmas ni plazo de entrega |
| ✏️ Se corrige | HU-4.1-02 Soportes de la solicitud de cheque | El rol "Departamento de Servicios Ambientales" **no aparece en ninguna RO**. La RO RHF 10.1 l y o le da esta tarea al **Área Responsable del Programa** |
| ✏️ Se precisa | HU-2.2-01 Visita técnica y evaluación espacial | La hace la **Delegación Regional** (como dice la HU y la RO 10.1 c y f): visita al predio con la poligonal trazada en el mapa, más el cruce con las capas del SIG |

> **Depuración (diciembre de 2026).** Antes había una HU-2.2-02 y un rol "Técnico de campo". **Se quitaron**
> porque no están en las HU del equipo: la visita de campo es de la Delegación Regional según la HU-2.2-01 y la
> RO RHF 10.1 c y f. La pantalla (con el trazo en el mapa) se quedó igual, ahora en la cuenta de la Delegación.
> También se quitó la firma electrónica del contrato: la RO 10.1 k pide firma y sello en papel a través de las
> Delegaciones, y la HU-2.8-01 solo pide registrar esas firmas. La firma digital del acta de la HU-5.2-01 sí
> se queda porque esa HU la pide ("registrar y firmar digitalmente la inspección final").

---

## Cómo se cumple la HU-2.2-01 en Restauración

### HU-2.2-01 | Visita técnica y evaluación espacial (parte de la visita al predio)

Texto de la HU: "Como **Delegación Regional** o Área Técnica deseo registrar la información de la visita de campo,
evaluar la poligonal y cruzar el polígono con capas geográficas mediante el SIG, considerando los datos técnicos
del predio y las restricciones aplicables, para generar el diagnóstico técnico preliminar".
En Restauración la visita la registra la Delegación con: la poligonal levantada, la cobertura arbórea, la zona
climática, la sobrevivencia (si es preservación), las hectáreas aptas por concepto, la lista de criterios que se
verifican en campo y las fotografías.

| Dato | Valor |
|---|---|
| Rol | Delegación Regional Forestal. En el sistema: `delegacion.<delegacion>@probosque.test` |
| Actividad | Pantalla **Visitas de campo** → "Registrar visita" → PDF del Diagnóstico Técnico |
| API | `GET /api/diagnosticos/guia/?solicitud=<id>`, `POST /api/diagnosticos/registrar/` |
| Fundamento | RO RHF, glosario ("Diagnóstico Técnico": lo emite la Delegación con visitas a predios y el SIG); 10.1 c y f (levantamiento en campo de la poligonal y datos técnicos); 8.1.1.1 a y d (cobertura máxima de 49% y sobrevivencia); 7.2 (hectáreas por concepto); 10.1 s (plantas por hectárea según la cobertura) |

**Criterios de aceptación**

1. Solo ve los predios de **su** delegación (RO 10.1 c: no se reciben solicitudes de otra delegación) y solo los que ya pasaron el cotejo (HU-2.1-01).
2. La poligonal de campo es obligatoria la primera vez y **sustituye** a la del registro. Se entrega de dos formas: **trazándola en el mapa satelital**, a partir del polígono del solicitante (arrastrar puntos, agregar con un clic o con el GPS del celular parado en cada esquina, quitar con un clic), o subiendo el archivo del GPS (KML, KMZ, GeoJSON o Shapefile en .zip). El mapa muestra las dos capas y el porcentaje que coinciden. Si coinciden menos de 90 %, pide anotar la desviación.
3. Cobertura arbórea mayor a 49 % o sobrevivencia menor al mínimo de su zona climática → el diagnóstico sale **No factible** con el motivo escrito.
4. Las hectáreas aptas de un concepto no pasan de lo que se pidió, y la suma no pasa de la superficie de la poligonal.
5. Todos los criterios de campo se contestan con Sí o No y se adjunta al menos una fotografía.
6. El sistema calcula el mínimo y el máximo de plantas (RO 10.1 s) y genera el PDF del Diagnóstico Técnico.
7. Sin diagnóstico, el Área Técnica no puede emitir el dictamen técnico, y la pantalla dice quién sigue. Ya emitido el dictamen, el diagnóstico no se edita.

Estado: ✅. Pruebas: `aprobacion/tests_restauracion.py` (`DiagnosticoTecnicoTests`).

---

## HU precisadas

### HU-2.2-01 | Visita técnica y evaluación espacial (cruce con capas)

**Como** Delegación Regional o Área Técnica **deseo** cruzar el polígono del predio con las capas geográficas del
SIG y con las demás solicitudes, **considerando** las áreas elegibles, Bosque de Agua, ANP y zonas críticas,
**para** conocer las restricciones y prioridades del predio antes del dictamen.

**Criterios de aceptación**

1. Las capas se cargan una vez con `python manage.py cargar_zonas <archivo> [--tipo ANP] [--reemplazar]` (GeoJSON, KML o Shapefile en .zip) en la tabla `ZonaEspecial`.
2. La visita de campo y el dictamen técnico muestran cada zona que toca el predio, con las hectáreas encimadas, y el mapa la dibuja.
3. El criterio de priorización **i** de la RO RHF 8.1.2 (Restauración Integral modalidad uno dentro de las áreas elegibles) lo contesta PostGIS. Si no hay capa cargada, queda en "No".
4. Un polígono que se encima con otra solicitud vigente impide el dictamen favorable (RO RHF 8.1.9 b, num. 14).

**Por definir:** no tenemos las capas oficiales de PROBOSQUE ni de la CONANP. `docs/pruebas/zonas_ficticias.geojson` es una capa **ficticia** solo para probar.

Estado: ✅ (con la capa de ejemplo).

### HU-4.1-02 | Soportes de la solicitud de pago (texto corregido)

**Texto original (PDF del equipo):** "Como Departamento de Servicios Ambientales deseo integrar, adjuntar y
consultar la documentación comprobatoria de cada solicitud de cheque…"

**Texto corregido:** **Como** Área Responsable del Programa **deseo** integrar, adjuntar y consultar la
documentación comprobatoria de cada solicitud de pago (cheque o transferencia) y remitirla a la Dirección de
Administración, Finanzas y de Gestión Documental, **considerando** el oficio de solicitud de pago de la Delegación
Regional, los soportes requeridos y su relación con el expediente del beneficiario, **para** sustentar el trámite
de pago.

| Dato | Valor |
|---|---|
| Fundamento | RO RHF 10.1 l) "La Instancia Ejecutora a través del Área Responsable del Programa genera la solicitud del recurso económico posterior a la recepción del oficio de solicitud de pago de la Delegación Regional" y 10.1 o) "…remitirá la solicitud de pago a la Dirección de Administración, Finanzas y de Gestión Documental". Igual en MFS (10.1 k y m) y PSAHEM (10.1 fracc. VIII) |
| Por qué se corrige | Ninguna de las 6 RO menciona un "Departamento de Servicios Ambientales" |
| En el sistema | Pantalla **Solicitudes de cheque**, cuenta `servicios@probosque.test` (la clave interna `servicios` no cambia para no romper a los otros programas); en pantalla, en el PDF y en el historial se llama "Área Responsable del Programa (solicitud de pago)" |
| Pendiente | El **oficio de solicitud de pago de la Delegación** que piden las RO todavía no es un soporte del sistema (los soportes son la solicitud de cheque y el recibo). Se propone al equipo |

### HU-5.2-01 | Verificación técnica final (firma del acta)

**Como** Delegación Regional **deseo** registrar y **firmar digitalmente** la
verificación final en campo, **considerando** la superficie contratada y la trabajada, **para** validar el
cumplimiento antes del cierre (RO RHF 8.2, 10.1 t y u, 8.1.9 c num. 4).

**Criterios de aceptación**

1. Solo se verifica con el contrato formalizado y el informe final del beneficiario.
2. Sin marcar "Firmo el acta" no se guarda. Al guardar se registran la fecha, la hora y una **huella SHA-256** de los datos de la visita.
3. El PDF del acta trae la sección "Firma electrónica del personal técnico". Si alguien cambia los datos después, la huella deja de coincidir y la pantalla lo avisa.
4. Con menos del 70 % de la superficie no hay ajuste: es incumplimiento. Con un ajuste, la segunda ministración se recalcula.

Es una firma electrónica **simple** (botón y huella) porque la HU pide "firmar digitalmente". No es la e.firma del SAT.

Estado: ⏸ **en espera del módulo 5**. Ya estaba hecha; se quitó para no chocar con la app `cierre` del compañero y
se vuelve a poner sobre la suya. Lista completa en [PENDIENTE_MODULO5.md](PENDIENTE_MODULO5.md).

---

## Lista final de Restauración

| HU | Título | Estado |
|---|---|---|
| 1.1-01 | Emisión y publicación de convocatorias | ✅ |
| 1.1-02 | Consulta de convocatorias y requisitos | ✅ |
| 1.2-01 | Integración de la solicitud y documentación | ✅ |
| 1.2-02 | Registro de solicitudes en ventanilla | ✅ Recepción → "Registrar en ventanilla" (queda `origen = VENTANILLA`) |
| 1.3-01 | Carga de información geográfica del predio | ✅ |
| 2.1-01 | Recepción y validación de expedientes | ✅ |
| 2.2-01 | Visita técnica y evaluación espacial (cruce con capas) | ✅ |
| **2.2-02** | **Diagnóstico técnico en campo (nueva)** | ✅ |
| 2.3-01 | Emisión de dictamen técnico | ✅ |
| 2.4-01 | Emisión de dictamen jurídico | ✅ |
| 2.5-01 | Consolidación y aprobación de listados | ✅ |
| 2.6-01 | Publicación y notificación de resultados | ✅ |
| 2.7-01 | Estructuración y validación de contratos | ✅ |
| 2.8-01 | Formalización de contratos y asignación de fechas | ✅ |
| 2.9-01 | Recepción de datos bancarios | ✅ |
| 3.1-01 | Reportes de cumplimiento | ✅ |
| 3.2-01 | Seguimiento e inspecciones | ✅ |
| 3.3-01 | Vale y entrega de planta | ✅ |
| 4.1-01 | Gestión de ministraciones | ✅ |
| 4.1-02 | Soportes de la solicitud de cheque | ✅ |
| 4.1-03 | Emisión de cheques o depósitos | ✅ |
| 4.1-04 | Notificación de pago disponible | ✅ |
| 4.2-01 | Gestión y notificación de reintegros | ✅ (registrar la devolución: hoy en el admin) |
| 4.2-02 | Consulta del requerimiento de reintegro | ✅ |
| 5.1-01 | Cierre de expediente e informe final | ⏸ En espera del módulo 5 ([PENDIENTE_MODULO5.md](PENDIENTE_MODULO5.md)) |
| 5.2-01 | Verificación técnica final (con firma) | ⏸ En espera del módulo 5 |
| 5.3-01 | Envío de datos finales al Padrón Único | ⏸ En espera del módulo 5 |
| ~~5.4-01~~ | ~~Generación del certificado de graduación~~ | 🗑️ No aplica a RHF |
| ~~5.5-01~~ | ~~Formalización y distribución del certificado~~ | 🗑️ No aplica a RHF |

Total: 27 historias de Restauración (28 del PDF − 2 quitadas + 1 nueva). 24 completas y 3 en espera del módulo 5
(ya estaban hechas; se vuelven a poner sobre la rama del compañero).
