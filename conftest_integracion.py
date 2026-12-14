# conftest.py — Tests de integración con BD real
# Copiar a tests/integration/conftest.py
# Requiere BD corriendo. Cada test arranca con tablas limpias.
#
# Lección ApoPosSoft: los tests unitarios con mocks nunca detectan
# incompatibilidades de schema. Usar desde el sprint de storage.

import asyncio
import pytest
import asyncpg
from src.storage.engine import StorageEngine  # ajustar al proyecto

DB_DSN = "postgresql://usuario:password@localhost/nombre_db"  # o desde .env


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def pool():
    p = await asyncpg.create_pool(
        DB_DSN,
        min_size=2,
        max_size=5,
        command_timeout=15.0,  # R3: siempre con timeout
    )
    yield p
    await p.close()


@pytest.fixture(scope="session")
async def storage(pool):
    engine = StorageEngine(pool)
    yield engine


@pytest.fixture(autouse=True)
async def clean_tables(pool):
    """Limpia todas las tablas antes de cada test. TRUNCATE CASCADE borra en orden correcto."""
    async with pool.acquire() as conn:
        # Listar en orden: primero las tablas con FKs, luego las referenciadas
        await conn.execute("""
            TRUNCATE TABLE
                tabla_hija_1,
                tabla_hija_2,
                tabla_padre_1,
                tabla_padre_2
            RESTART IDENTITY CASCADE
        """)
    yield
    # No limpiar después — el próximo test lo hará al inicio


# ── Ejemplo de test de integración ──────────────────────────────────────────

async def test_crear_y_leer_registro(storage):
    # Insertar
    id_ = await storage.crear_algo(campo1="valor", campo2=42)
    assert id_ is not None

    # Leer
    registro = await storage.obtener_algo(id_)
    assert registro["campo1"] == "valor"
    assert registro["campo2"] == 42


async def test_fk_se_respeta(storage):
    """Verificar que la FK funciona — si el padre no existe, debe fallar."""
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await storage.crear_hijo(padre_id=99999)  # padre no existe


async def test_tipos_de_columna(storage):
    """
    Verificar tipos reales en BD vs tipos Python.
    Lección ApoPosSoft: direction_diverging era bool en Python pero varchar en BD.
    """
    id_ = await storage.crear_algo(campo_varchar="UP", campo_bool=True)
    registro = await storage.obtener_algo(id_)
    assert isinstance(registro["campo_varchar"], str)   # no bool
    assert isinstance(registro["campo_bool"], bool)     # no int
