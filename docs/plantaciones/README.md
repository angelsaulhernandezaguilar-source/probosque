# Plantaciones Sustentables (PS) en el sistema

**Idea central:** el sistema ya llevaba una solicitud de Plantaciones por todo el trámite igual que a los otros
programas. Lo que faltaba eran las reglas propias de sus Reglas de Operación (RO PS 2026, Gaceta del 27 de enero
de 2026): cuánto dinero y cuánta planta toca según el concepto, y cuánto se paga al final según lo que de verdad
se plantó. Ahora **esos números los calcula el sistema y nadie los escribe a mano**, y el trámite **se detiene con
el motivo escrito** cuando una regla no se cumple.

No se agregaron servicios al archivo general ni pantallas nuevas: todo entra como validación dentro de las
historias de usuario que ya existían. La revisión de las historias contra las 38 necesidades del programa está en
[`HISTORIAS_PS.md`](HISTORIAS_PS.md).

---

## 1. Qué se agregó

| # | Regla de las RO | HU | Dónde se ve | Qué hace el sistema |
|---|---|---|---|---|
| 1 | Tres conceptos de apoyo con superficie mínima y máxima (RO 7.2) | HU-1.2-01 | Registro (FO-PB-501A) | No registra la solicitud si la superficie sale del rango del concepto o si el desglose suma más que lo solicitado |
| 2 | Monto por hectárea (RO 7.2) | HU-2.5-01 | Listados | El monto es tarifa × superficie; el Comité no puede aprobar otro |
| 3 | Planta por hectárea (RO 7.2, tabla "Apoyos por hectárea") | HU-3.3-01 | Entrega de planta | Muestra cuánta planta corresponde y no deja que los vales amparen más |
| 4 | Actividades hasta el último día hábil de septiembre (RO 7.2, criterio general 5) | HU-2.8-01 | Formalización | La fecha límite de las obligaciones no puede pasar de ese día |
| 5 | Verificación en campo: planta en el 100% de la superficie y mínimo 70% ejecutado (RO 7.2, criterios generales 9 y 10) | HU-3.2-01 | Seguimiento | La evaluación final pide el porcentaje ejecutado y si la planta quedó distribuida; con eso decide "cumple" o "no cumple" |
| 6 | Segunda ministración "del 30% o la parte proporcional del porcentaje realizado" (RO 7.2) | HU-4.1-02 | Solicitudes de cheque | Al turnarla, ajusta el monto a lo ejecutado y lo anota en el historial |
| 7 | Menos del 70% → reintegro (RO 8.1.9 c, inciso c) | HU-4.1-02 y HU-4.2-01 | Solicitudes de cheque | No deja turnar la segunda ministración y dice que corresponde el reintegro |
| 8 | Concepto III sin recurso económico (RO 7.2 III) | HU-4.1-01 | Ministraciones | No se asignan ministraciones: el apoyo es la planta |

### Conceptos, montos y planta (RO 7.2)

| Concepto | Monto | Superficie | Planta por hectárea |
|---|---|---|---|
| I. Plantación Forestal Comercial maderable y no maderable | $10,000/ha (70% y 30%) | 1 a 150 ha | Maderable 1,100 · Navideño 2,000 a 2,500 · No maderables 800 a 2,500 |
| II. Mantenimiento de plantaciones y sistemas agroforestales | $5,000/ha (70% y 30%) | 0.5 a 150 ha | Reposición, hasta 1,250 |
| III. Mantenimiento de plantaciones navideñas | Sin recurso económico | desde 0.5 ha | Reposición, hasta 1,250 |

Ejemplo: 3 ha del concepto I, con 2 ha maderables y 1 ha navideña → apoyo de $30,000 ($21,000 y $9,000) y entre
4,200 y 4,700 plantas.

### Verificación final y segunda ministración

La Delegación registra la evaluación final (visita de campo, con el FO-PB-509-A). En Plantaciones captura además el
**porcentaje de la superficie con actividades realizadas** y **si la planta quedó repartida en toda la superficie**.

| Lo que encuentra en campo | Resultado | Apoyo final | Segunda ministración |
|---|---|---|---|
| 100% y planta distribuida | Cumple | 100% | el 30% completo |
| 70% a 99% y planta distribuida | Cumple (ajuste) | total × % ejecutado | lo que falta después del 70% ya pagado |
| Menos de 70%, o planta concentrada en una fracción | No cumple | solo lo ya pagado | no se paga: corresponde el reintegro |

Ejemplo con un apoyo de $20,000 (primera de $14,000): con 85% ejecutado el apoyo final es de $17,000 y la segunda
ministración baja de $6,000 a $3,000. Con 55% no hay segunda y la Unidad Jurídica notifica el reintegro (HU-4.2-01).

---

## 2. Dónde está en el código

| Archivo | Qué tiene |
|---|---|
| `backend/registro/apoyos.py` (sección Plantaciones) | Tabla de conceptos, `validar_formulario_ps`, `calcular_apoyo_ps`, `plantas_ps` y `ajuste_ps`. Aquí se cambia si las RO cambian |
| `backend/registro/models.py` | `Solicitud.clean()` valida al registrar; `Solicitud.apoyo` y `Solicitud.planta` (calculados, salen en la API) |
| `backend/registro/plazos.py` | `ultimo_dia_habil_de_septiembre` |
| `backend/aprobacion/models.py` | `Formalizacion.clean()`: tope de la fecha límite |
| `backend/seguimiento/models.py` | `Inspeccion.porcentaje_ejecutado` y `planta_distribuida` (migración `0002_verificacion_plantaciones`), `revisar_verificacion_ps` y `ValePlanta.revisar_planta_ps` |
| `backend/finanzas/models.py` | `motivos_segunda_ps`, `segunda_ajustada_ps`, `ajustar_segunda_ps` y la regla del concepto III en `asignar_esquema` |
| `backend/finanzas/tests_plantaciones.py` | 18 pruebas; cada una cita la regla que revisa |
| `backend/aprobacion/management/commands/escenario_plantaciones.py` | El escenario completo (sección 4) |
| `frontend/.../utilidades/plantaciones.js` | Las mismas reglas en el navegador, para avisar antes de enviar (con sus pruebas) |
| `frontend/.../paginas/Seguimiento.jsx`, `EntregaPlanta.jsx`, `Formalizacion.jsx` | Los campos y avisos nuevos |

**Base de datos:** solo se agregan dos columnas opcionales a `seguimiento_inspeccion`. Se quedan vacías en los
demás programas y en las evaluaciones intermedias. El monto, la planta y el ajuste no se guardan: se calculan cada
vez con los datos de la solicitud, así que no pueden quedar desfasados.

**Solicitudes anteriores:** las reglas del registro solo se aplican a solicitudes nuevas. Una solicitud vieja sin
concepto no se bloquea; simplemente no tiene cálculo automático y sigue como antes.

Para probarlo:

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test registro aprobacion seguimiento finanzas
cd frontend/probosque-registro && npm test
```

---

## 3. Por definir con PROBOSQUE

Son lecturas de las RO que el equipo tomó para poder programar; si PROBOSQUE dice otra cosa, se cambia en un solo lugar.

| Tema | Cómo quedó | Dónde se cambia |
|---|---|---|
| "Parte proporcional del porcentaje realizado" | Se calcula sobre el apoyo total (total × %), igual que en Restauración. La otra lectura sería 30% × % | `ajuste_ps` |
| 1,250 piezas del concepto III | Por hectárea, porque la tabla se titula "Apoyos por hectárea" | `PLANTA_REPOSICION` |
| Tipos que no son maderable ni navideño (agave, celulósico, follaje, agroforestal...) | Usan el rango de "no maderables", 800 a 2,500 por ha | `TIPOS_PLANTACION_PS` |
| Septiembre de qué año | El septiembre siguiente a la firma del contrato | `ultimo_dia_habil_de_septiembre` |
| Concepto II sin presupuesto ("solo planta") | El monto es siempre $5,000/ha; el caso sin recurso no está modelado | `calcular_apoyo_ps` |

---

## 4. Escenario completo y observaciones del profesor

**Idea central:** un solo comando lleva una solicitud de Plantaciones desde el registro hasta el último pago,
usando la API igual que el portal, y en el camino intenta lo que las RO prohíben para mostrar que el sistema lo
detiene con el motivo escrito.

```bash
docker compose exec backend python manage.py escenario_plantaciones                  # 85% ejecutado: ajuste
docker compose exec backend python manage.py escenario_plantaciones --ejecutado 100  # se paga completo
docker compose exec backend python manage.py escenario_plantaciones --ejecutado 55   # sin segunda: reintegro
```

Usa 3 ha del concepto I (2 maderables y 1 navideña). Así se suman los montos:

| Ejecutado en campo | Aprobado | Primera (70%) | Segunda | Apoyo final |
|---|---|---|---|---|
| 100% | $30,000 | $21,000 | $9,000 | $30,000 |
| 85% | $30,000 | $21,000 | $4,500 (parte proporcional) | $25,500 |
| 55% | $30,000 | $21,000 | no se paga: reintegro | $21,000 ya pagados |

Reglas que el escenario comprueba (el sistema contesta con el motivo): el Comité no aprueba un monto distinto al
de las RO, la fecha límite no pasa del último día hábil de septiembre, el vale no ampara más planta que la tabla,
la segunda ministración no se turna sin la verificación final y, con menos del 70%, no hay segunda ministración.

### Observaciones del profesor frente a Plantaciones

✅ comprobado con el escenario · 🟢 pantalla general del portal (viene de la rama de Restauración, no depende del
programa) · ⏳ falta para Plantaciones

| Observación | Estado | Cómo queda en Plantaciones |
|---|---|---|
| Que la historia de usuario concuerde con la implementación | ✅ | [`HISTORIAS_PS.md`](HISTORIAS_PS.md): las 38 necesidades con su historia y su estado |
| Escenario completo de principio a fin | ✅ | `escenario_plantaciones` |
| Script para ver cómo se suman los montos | ✅ | El mismo comando, con `--ejecutado` (tabla de arriba) |
| Script de estadísticas | ⏳ | El comando `estadisticas` se quitó junto con el módulo 5; regresa con esa rama |
| Revisar escenarios de cada programa | ✅ | Plantaciones tiene el suyo; Restauración usa `escenario_completo` |
| Cola de atención del Comité | ✅ | El expediente se asigna a un integrante y el listado no se aprueba sin su voto |
| Dictámenes aprobados y que el monto concuerde | ✅ | El listado rechaza un monto distinto a tarifa × superficie |
| Número del criterio de priorización para ir sumando | ⏳ | Plantaciones aún no tiene dictamen técnico, así que no hay puntaje que sumar (RO 8.1.2) |
| Desempate por fecha y hora de la solicitud | 🟢 | El listado ordena por `recibida_en`; sin puntaje, en Plantaciones ese es hoy el único orden |
| Rol Presidencia y cierre de acciones del Comité | ⏳ | La cuenta `presidente@` existe; el cierre es del módulo 5 |
| Flujo y reglas de operación | ✅ | Secciones 1 y 3 de este documento |
| Todo lo generado se revisa en el expediente | 🟢 | `/#/expediente/<folio>`, la carpeta con pestañas |
| Ministraciones como una nómina | 🟢 | Pantalla Nómina; el escenario paga las dos ministraciones con comprobante |
| Avisar que hay dinero, listado de pagados y comprobante | ✅ | Paso "Ventanilla avisa que hay dinero" del escenario |
| Contrato: obligaciones según el programa | ✅ | Cláusulas de Plantaciones y tope de septiembre en la formalización |
| Firma con botón e identificador; en firma, firmado y PDF guardado | ✅ | Paso "Beneficiario firma con el botón" (huella SHA-256) |
| Formato de reporte simple | 🟢 | En Plantaciones solo se usa el informe final (aviso de término) |
| Solicitudes como un folder con pestañas | 🟢 | El mismo expediente con pestañas |
| Anotar desviaciones de la parte técnica | ⏳ | La verificación final ya guarda observaciones y el porcentaje; el campo de desviaciones está en la visita de campo, que es solo de Restauración |
| Visita de campo con mapa, checklist y otra capa | ⏳ | Existe para Restauración; falta abrirla a Plantaciones (necesidades 11, 16 y 22) |

Las pantallas marcadas 🟢 no se revisaron una por una en el navegador con un expediente de Plantaciones; el
escenario deja uno listo para hacerlo (`PS-...`, cuenta `escenario-plantaciones-N@datos-prueba.mx`).

---

## 5. Lo que falta de Plantaciones

> **Orden de fusión:** esta rama está montada sobre `restauracion-hidrologico` (PR de Restauración) para no chocar
> con ella. Ese PR entra primero a `main`; después entra este, ya sin conflictos entre los dos. Las cláusulas del
> contrato y la visita de campo de esa rama ya están disponibles aquí.

| Pendiente | Por qué no entró | Depende de |
|---|---|---|
| Dictamen técnico de Plantaciones y diagnóstico de campo (RO 10.1 c y f; causales VII y X de 8.1.2) | Hoy el dictamen técnico solo existe para Manejo Forestal. La rama de Restauración trae la visita de campo y el cruce con capas; conviene reutilizarla en vez de hacer otra | PR de Restauración |
| Cláusulas del contrato según las RO de Plantaciones | Ya están en `clausulasContrato.js` (vienen de la rama de Restauración); no hubo que escribirlas | Listo al fusionar el PR de Restauración |
| Puntaje de priorización (RO 8.1.2) | Los criterios de Plantaciones ya vienen en la rama del cierre | PR del módulo 5 |
| Firma y sello de la verificación final, cierre y padrón | Es el módulo 5. La verificación final de ese módulo deberá leer el porcentaje que aquí se captura | PR del módulo 5 |
| Plazo de 10 días hábiles para firmar el contrato (RO 8.1.9 b, inciso d) | Bloquear la firma tardía deja el expediente sin salida mientras no exista la baja de la persona | Definir la baja |
| Salir del Listado de Personas Beneficiarias Incumplidas con acuerdo del Comité (RO 8.1.9, últimos párrafos) | El bloqueo existe, pero hoy solo se quita en el admin | HU-4.2-01 |
| Máximo de polígonos por superficie (RO 7.2, criterio general 2) | No se cuenta cuántos polígonos trae el archivo | HU-1.3-01 |
| Plazo de 30 días hábiles para enviar la verificación (RO 7.2, criterio general 6) | Es un plazo interno de la Delegación; no se avisa | HU-3.2-01 |
| Inventario de planta por especie en el vivero | No hay historia de usuario que lo pida | Decisión del equipo |
