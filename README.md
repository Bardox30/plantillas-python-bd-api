# Plantillas Python + BD + API

Plantillas de código y reglas para empezar proyectos en Python con PostgreSQL
(asyncpg), API REST y datos externos. Salen de los errores reales de un proyecto
anterior (~9,600 errores en producción): ver [`LECCIONES.md`](LECCIONES.md) con las
15 reglas, de R1 a R15.

## Plantillas

| Archivo | Para qué | Dónde copiarlo | Regla |
|---|---|---|---|
| [`asyncpg_pool.py`](asyncpg_pool.py) | Pool de conexiones con `command_timeout` | `src/storage/pool.py` | R3 |
| [`conftest_integracion.py`](conftest_integracion.py) | Tests de integración con BD real y tablas limpias | `tests/integration/conftest.py` | R1, R5 |
| [`repositorio_base.py`](repositorio_base.py) | Patrón repositorio: nadie toca el pool directamente | `src/storage/repositories/` | R8, R14 |
| [`patron_funcion_pura.py`](patron_funcion_pura.py) | Lógica pura separada del coordinador con I/O | Base de cualquier módulo | R7 |
| [`websocket_con_filtro.py`](websocket_con_filtro.py) | WebSocket que descarta datos de entidades desconocidas | `src/collector/` | R2, R12 |
| [`pyproject_pytest.toml`](pyproject_pytest.toml) | pytest con 3 niveles: unitarios, integración y funcionales | Fusionar con `pyproject.toml` | R1 |
| [`checklist_sprints.md`](checklist_sprints.md) | Qué revisar antes de cerrar cada sprint | Documentación del proyecto | Todas |

## Orden de desarrollo recomendado (R15)

1. Schema de BD con tipos correctos
2. Repositorio + tests de integración
3. Colector de datos + filtro de datos externos
4. Lógica de negocio (funciones puras)
5. API REST
6. Motor principal
7. Interfaz (una sola: web o TUI, no ambas)
8. Tests funcionales de punta a punta
9. Funciones adicionales

## Licencia

[MIT](LICENSE)
