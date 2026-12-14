# Checklist por sprint — Proyecto Python + BD + API

Revisar antes de dar un sprint por terminado.

---

## Sprint 1 — Schema de BD

- [ ] Todas las columnas tienen tipo explícito (VARCHAR, BOOLEAN, NUMERIC — no TEXT genérico para todo)
- [ ] FKs definidas con ON DELETE comportamiento explícito
- [ ] Columnas nullable marcadas como tal (no asumir NOT NULL por defecto)
- [ ] Índices añadidos para las columnas que se van a filtrar con WHERE/LIKE
- [ ] Si hay LIKE con LOWER(): índice funcional `CREATE INDEX ON tabla (LOWER(col) text_pattern_ops)`
- [ ] Constraints CHECK para columnas con valores fijos (ej: status IN ('open','closed'))

---

## Sprint 2 — Storage / Repositorio

- [ ] StorageEngine creado — ningún otro módulo accede al pool directamente
- [ ] Modelo de datos Python creado que mapea 1:1 con cada tabla (dataclass o TypedDict)
- [ ] Pool creado con `command_timeout=15.0`
- [ ] `tests/integration/conftest.py` creado con TRUNCATE CASCADE autouse=True
- [ ] Al menos 5 tests de integración contra BD real (CRUD básico + FK violation + tipos)
- [ ] Verificado que los tipos Python coinciden con los tipos de BD (str↔VARCHAR, bool↔BOOLEAN)

---

## Sprint 3 — Colector de datos externos

- [ ] Filtro de tokens/entidades no suscritas antes de cualquier INSERT
- [ ] Datos externos usan `ON CONFLICT DO NOTHING` o verificación FK previa
- [ ] No se aplican transformaciones (.upper(), .lower()) a IDs externos
- [ ] Reconexión automática con backoff exponencial
- [ ] TickBuffer u otro buffer con flush periódico (no una query por evento)
- [ ] Backup en disco si BD no disponible

---

## Sprint 4+ — Lógica de negocio

- [ ] Toda función con lógica pura (sin await, sin I/O) es función de módulo, no método de clase
- [ ] Tests unitarios para cada función pura (sin BD, sin mocks complejos)
- [ ] La clase coordinadora solo orquesta — no tiene lógica de negocio inline
- [ ] Operaciones que modifican >1 tabla usan `async with conn.transaction()`
- [ ] Ningún límite/threshold hardcodeado — todo en .env o settings

---

## Sprint API

- [ ] Documentar la convención del helper fetch del frontend (¿retorna JSON o Response?)
- [ ] Errores HTTP retornan JSON con `{"detail": "mensaje legible"}`, no el status code crudo
- [ ] Endpoints que pueden no tener datos retornan lista vacía [], no 404

---

## Antes de primera ejecución en producción

- [ ] `tests/functional/` con al menos 1 flujo E2E completo
- [ ] Revisar logs de error después de 30 minutos corriendo
- [ ] Verificar que no hay FK violations en los primeros logs
- [ ] Confirmar que todos los límites de riesgo son configurables (no hardcodeados)

---

## Reglas que nunca se negocian (R1–R5)

1. Tests de integración desde el sprint de storage
2. Filtrar datos externos antes de insertar
3. command_timeout=15.0 en asyncpg
4. Un solo interfaz (web O terminal)
5. Tipos de columna verificados contra BD real
