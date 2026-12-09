# ⚠️ Pendiente: volver a poner lo de Restauración en el módulo 5

**Por qué existe este documento.** Otro integrante del equipo hizo el **módulo 5 · Cierre** en la rama
`formularios`: su app `cierre` tiene `VerificacionFinal`, `Cierre` y `Certificado`. Restauración (RHF) tenía su
propia app `cierre` con `VerificacionFinal`, `CierreExpediente`, padrón e informe estadístico. Las dos apps no
pueden convivir (mismo nombre de app y las dos con su `0001_initial`), así que **se quitó lo de RHF del módulo 5**
para que su rama entre limpia a `main`.

**Esto NO se descarta.** Son reglas de las RO de Restauración. Cuando la rama del módulo 5 ya esté en `main`,
hay que **volver a agregar todo lo de la lista de abajo sobre su app `cierre`** (no crear otra).

- Código completo antes de quitarlo: commit `7e89b57` (rama `restauracion-hidrologico`). Se ve con
  `git show 7e89b57:backend/cierre/models.py`.
- Copia de los archivos: [`pendiente_modulo5/`](pendiente_modulo5/)
  - `backend/cierre/`: la app completa (modelos, vistas, serializers, admin, migraciones, pruebas y el comando
    `estadisticas`).
  - `frontend/VerificacionFinal.jsx` y `frontend/CierreExpedientes.jsx`: las dos pantallas.
  - `frontend/fragmentos_quitados.md`: cada pedazo que se quitó de `App.jsx`, `usuarios.js`, `Almacen.jsx`,
    `documentos.js`, `restauracion.js`, `Documento.jsx` y de las pruebas, con el archivo de donde salió.

---

## Lista para volver a agregar (marcar cuando ya esté)

### A. HU-5.2-01 · Verificación técnica final de Restauración (lo más importante)

- [ ] **La hace la Delegación Regional** (`delegacion.<delegacion>@probosque.test`), igual que la visita de campo
  (HU-2.2-01). Solo ve los predios de su delegación. (La copia de respaldo ya usa
  `ROLES.DELEGACION`: el rol "Técnico de campo" se quitó en la depuración contra las HU.)
- [ ] Solo se verifica con el **contrato formalizado** y el **informe final** del beneficiario (RO RHF 10.1 t).
- [ ] Plazos: fecha límite de las actividades y de la verificación (`fecha_limite_actividades()`,
  `fecha_limite_verificacion()`, RO 10.1 t).
- [ ] **Lista de verificación** con Sí/No (`LISTA_VERIFICACION`): actividad obligatoria, actividades alternas,
  trabajos dentro del polígono, densidad de plantación y planta establecida (RO 7.2.1 a 7.2.3, 8.1.7 h y k,
  8.1.8 g y j, 8.1.9 c num. 5, 10.1 u).
- [ ] Captura: fecha de la visita, técnico, **superficie trabajada**, plantas establecidas, sobrevivencia,
  observaciones y **al menos una foto** (`EvidenciaVerificacion`).
- [ ] **Resultado calculado** con la superficie trabajada contra la contratada (RO 8.1.9 c num. 4 y 10.1 u):
  - menos de **70 %** o un "No" en la lista → **INCUMPLIMIENTO**;
  - **100 %** → **CONCLUIDO**;
  - entre 70 % y 100 % → **AJUSTE** proporcional.
- [ ] **Firma electrónica simple del acta**: casilla "Firmo el acta" obligatoria, fecha y hora, y **huella
  SHA-256** de los datos. Si alguien cambia un dato después, la pantalla avisa que la huella ya no coincide.
- [ ] **PDF del acta de verificación** (`actaVerificacionDe` en `documentos.js`), con su sección "Firma
  electrónica del personal técnico". Ruta `/documento/verificacion/:folio`.
- [ ] Pantalla **"Verificación final"** en el menú del rol `campo`, con su contador en el inicio (predios con
  informe final y sin acta).
- [ ] Validaciones en React: `resultadoVerificacion()` y `validarVerificacion()` (en `restauracion.js`), con sus
  pruebas.

### B. La segunda ministración de Restauración depende de la verificación (módulo 4)

Hoy, en `finanzas/models.py`, la segunda ministración de RHF solo pide el informe final. Hay que regresar:

- [ ] `motivos_segunda_rhf()`: **sin verificación final no se turna** la segunda ministración (RO RHF 10.1 n).
- [ ] Con **INCUMPLIMIENTO no se paga** la segunda y la Unidad Jurídica gestiona el reintegro (RO 8.1.9 c).
- [ ] `esquemas_de()`: con **AJUSTE**, la segunda es "la parte proporcional del porcentaje realizado"
  (RO RHF 7.2): `montos = [montos[0], verificacion.segunda_ministracion]`. Si queda en $0.00 no hay nada que pagar.
- [ ] El comando `escenario_completo` vuelve a hacer la verificación antes de la segunda ministración y termina
  con el cierre (`cerrado: sí`).

### C. HU-5.1-01 · Cierre del expediente (Presidencia del Comité)

- [ ] El cierre lo registra la **Presidencia del Comité** (rol `presidente`) con el **acuerdo** del Comité
  (RO RHF 8.2: graduación = dar por concluido, **sin certificado**).
- [ ] No se cierra si falta algo (`motivo_sin_cierre()`): contrato formalizado, **verificación final en RHF** (en
  los demás programas, la inspección final que cumple), ministraciones asignadas y todas pagadas.
- [ ] Se guarda una foto del **informe final** (monto aprobado, total pagado, ministraciones, reportes,
  inspecciones, porcentaje verificado) y se anota `EXPEDIENTE_CERRADO` en el historial.
- [ ] PDF del informe final (`informeFinalDe`) y pantalla **"Cierre"** en el menú de la Presidencia.
- [ ] **Informe estadístico por programa** (solicitudes por estado, beneficiarias, monto aprobado, pagado y
  cerrados) en la pantalla y en el comando `python manage.py estadisticas`.

### D. HU-5.3-01 · Padrón

- [ ] CSV del **Padrón Único** solo con los expedientes concluidos (con BOM para que Excel abra los acentos).

### E. HU-5.4-01 y 5.5-01 · Certificado

- [ ] Recordar que en Restauración **no aplican**: la RO RHF 8.2 no prevé certificado
  (ver [HISTORIAS_RHF.md](HISTORIAS_RHF.md)). Si el módulo 5 genera certificados, que **no** los pida a RHF.

---

## Lo que NO se quitó (no era del módulo 5)

Estaba dentro de la app `cierre` de RHF, pero es del módulo 2, así que se pasó a `aprobacion` y sigue funcionando:

- La cola de votos del Comité (`RevisionComite`) se pasó a `aprobacion` (migración `0012`), pero después **se quitó**
  (migración `0013`) porque las HU no piden vocales. Esa **no** hay que volver a ponerla.
- Lista oficial pública sin datos personales (`/api/publico/resultados/`, HU-2.6-01).
- Comando `escenario_completo` → `aprobacion/management/commands/` (ahora termina en la segunda ministración).
- Pruebas de Restauración → `aprobacion/tests_restauracion.py` y `aprobacion/tests_lista_oficial.py`.

## Al actualizar una base que ya tenía la app `cierre` de RHF

Las tablas `cierre_*` viejas estorban a la app `cierre` del compañero. **Antes** de traer este cambio:

```bash
docker compose exec backend python manage.py migrate cierre zero
```

Esto **borra las tablas de verificaciones, cierres y cola del Comité** (solo datos de prueba). Después se trae
el cambio y se corre `migrate`.
