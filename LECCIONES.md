# Lecciones aprendidas — ApoPosSoft (junio 2026)

Estas reglas se aplican proactivamente en cualquier proyecto nuevo con Python, BD y API REST.
Las plantillas de código citadas están en este mismo repositorio.

**Por qué:** ApoPosSoft (un bot de trading para Polymarket, ya abandonado) tuvo ~9,600 errores en producción y varios bugs críticos que hubieran sido
evitables con estas reglas desde el inicio.

**Cómo aplicarlas:** al empezar un nuevo proyecto, revisar esta lista antes de cada sprint.
Si un sprint toca storage → exigir tests de integración. Si toca señales externas → exigir filtro FK.

---

## Reglas de desarrollo (ordenadas por impacto)

### 🔴 Críticas — aplican desde el sprint 1

**R1 — Tests de integración desde el sprint de storage**
No esperar al final. En el mismo sprint donde se crea el repositorio de BD, crear el conftest.py
con BD real y al menos 3 tests de integración. Los tests unitarios con mocks nunca detectan
incompatibilidades de schema (tipos de columna, FKs, constraints).
→ Plantilla: [`conftest_integracion.py`](conftest_integracion.py)

**R2 — Filtrar datos externos antes de insertar**
Todo dato que llega de fuera (WebSocket, API externa, scraping) puede referenciar entidades
que no existen en nuestra BD. Siempre: verificar FK antes de insertar, o usar
`INSERT ... ON CONFLICT DO NOTHING`. Nunca confiar en que los datos externos son consistentes.
ApoPosSoft: 9,424 FK violations por ticks de tokens no suscritos.

**R3 — command_timeout en asyncpg desde el día 1**
```python
pool = await asyncpg.create_pool(dsn, min_size=2, max_size=10, command_timeout=15.0)
```
Sin timeout, un query colgado paraliza todo el proceso indefinidamente.

**R4 — Un solo interfaz de usuario**
Elegir entre web SPA o TUI desde el inicio. Construir los dos duplica esfuerzo y genera bugs
propios en cada uno. ApoPosSoft construyó TUI + SPA web → la TUI quedó como deuda técnica.

**R5 — Tipos de columna en BD y código en el mismo sitio**
Definir un modelo Python (dataclass o TypedDict) que mapee 1:1 con cada tabla. Si la columna
es VARCHAR, el tipo Python es str. Si es BOOLEAN, es bool. Los tests de integración verifican
que el mapeo es correcto. ApoPosSoft: `direction_diverging` era bool en Python pero varchar en BD.

---

### 🟡 Importantes — aplican antes de producción

**R6 — Límites de riesgo/configuración en .env, nunca hardcodeados**
Todo valor que puede necesitar cambio en producción sin redeployar va en .env:
límites de capital, timeouts, intervalos de polling, thresholds de score.
ApoPosSoft: `_MAX_CONCURRENT_SAME_DIR = 3` y `_MAX_ASSET_EXPOSURE_USDC = 150` hardcodeados.

**R7 — Funciones puras separadas de I/O**
Cada módulo = funciones puras (sin BD, sin red, testables en ms) + clase coordinadora (I/O).
Nunca mezclar lógica de negocio con llamadas a BD en la misma función.
→ Plantilla: [`patron_funcion_pura.py`](patron_funcion_pura.py)

**R8 — Transacciones atómicas cuando se modifican >1 tabla**
Si una operación actualiza tabla A y tabla B, usar `async with conn.transaction()`.
Si falla a mitad, el rollback es automático. Sin esto, los datos quedan inconsistentes.
ApoPosSoft: close_sim_trade + update_capital no eran atómicos → trades cerrados con capital incorrecto.

**R9 — No transformar IDs externos**
Nunca aplicar .upper(), .lower(), strip() u otras transformaciones a IDs que vienen de APIs externas.
Los IDs son opacos — si el proveedor usa `0xAbC`, guardarlo exactamente así.
ApoPosSoft: condition_ids de Polymarket corrompidos con .upper().

**R10 — CHANGELOG desde el día 1**
Cada cambio documentado con: archivos modificados, descripción del POR QUÉ, tests añadidos, total tests.
Formato: `## #NNN · Nombre · YYYY-MM-DD`
Indispensable para entender el proyecto semanas después.

---

### 🟢 Buenas prácticas confirmadas (mantener en próximos proyectos)

**R11 — Score/confidence con floor bajo**
En sistemas de scoring, el floor mínimo debe dejar margen para diferenciar señales débiles.
Un floor muy alto colapsa todas las señales mediocres al mismo valor.
ApoPosSoft: bajar floor de 0.40 → 0.30 mejoró la diferenciación en mercados laterales.

**R12 — Retry con backoff exponencial en I/O externa**
Todo llamado a API externa o WebSocket debe tener retry con backoff: 0.5s, 1s, 2s...
Nunca retry inmediato (agota cuota) ni sin límite (loop infinito).

**R13 — ML como nudge, nunca como decisor principal**
Los modelos ML en sistemas de trading/predicción deben ajustar ligeramente una señal
ya calculada (±0.05), no decidir por sí solos. Requieren holdout 80/20 real, nunca
evaluar accuracy sobre el training set.

**R14 — Patrón repositorio estricto**
Ningún componente accede a `storage._pool` directamente. Todo pasa por métodos del repositorio.
Si un componente necesita un query que el repositorio no tiene → añadir el método al repositorio.
→ Plantilla: [`repositorio_base.py`](repositorio_base.py)

**R15 — Orden de desarrollo recomendado**
1. Schema BD + tipos correctos
2. Repositorio + tests de integración
3. Colector de datos + filtro de externos
4. Lógica de negocio (funciones puras)
5. API REST
6. Motor principal
7. Interfaz (web)
8. Tests funcionales E2E
9. Features adicionales (ML, configuración avanzada...)
