# repositorio_base.py — Patrón repositorio con asyncpg
# Copiar a src/storage/repositories/nombre.py
#
# Lección ApoPosSoft:
# - Ningún componente accede a storage._pool directamente
# - La TUI y la API son clientes distintos del mismo repositorio
# - Si necesitas un query nuevo → añadir método aquí, no hacer SQL inline

import asyncpg
from dataclasses import dataclass
from typing import Optional


# ── 1. Modelo de datos (mapea 1:1 con la tabla) ──────────────────────────────
# Lección ApoPosSoft: definir los tipos aquí previene discrepancias con BD.
# Si la columna es VARCHAR → str. Si es BOOLEAN → bool. No mezclar.

@dataclass
class Producto:
    id: int
    nombre: str           # VARCHAR en BD
    precio: float         # NUMERIC en BD
    activo: bool          # BOOLEAN en BD
    categoria: str        # VARCHAR en BD, no Enum — la BD decide los valores válidos


# ── 2. Repositorio ────────────────────────────────────────────────────────────

class ProductoRepository:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def crear(self, nombre: str, precio: float, categoria: str) -> int:
        async with self._pool.acquire() as conn:
            return await conn.fetchval(
                """
                INSERT INTO productos (nombre, precio, activo, categoria)
                VALUES ($1, $2, TRUE, $3)
                RETURNING id
                """,
                nombre, precio, categoria,
            )

    async def obtener(self, id_: int) -> Optional[Producto]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, nombre, precio, activo, categoria FROM productos WHERE id=$1",
                id_,
            )
        if row is None:
            return None
        return Producto(**dict(row))

    async def listar_activos(self) -> list[Producto]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, nombre, precio, activo, categoria FROM productos WHERE activo=TRUE"
            )
        return [Producto(**dict(r)) for r in rows]

    async def actualizar_precio(self, id_: int, nuevo_precio: float) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                "UPDATE productos SET precio=$1 WHERE id=$2", nuevo_precio, id_
            )
        return result == "UPDATE 1"

    async def insertar_externo_seguro(self, nombre: str, ref_id: int) -> bool:
        """
        R2: datos externos pueden referenciar FKs que no existen.
        Usar ON CONFLICT DO NOTHING o verificar antes.
        """
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                INSERT INTO productos_externos (nombre, ref_id)
                VALUES ($1, $2)
                ON CONFLICT DO NOTHING
                """,
                nombre, ref_id,
            )
        return result == "INSERT 0 1"


# ── 3. StorageEngine central (agrega todos los repositorios) ─────────────────

class StorageEngine:
    """
    Punto de entrada único para toda la BD.
    Los demás módulos reciben StorageEngine, nunca el pool directamente.
    """
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool
        self.productos = ProductoRepository(pool)
        # self.usuarios = UsuarioRepository(pool)
        # self.pedidos  = PedidoRepository(pool)

    # Métodos de conveniencia que combinan repositorios en operaciones atómicas
    async def comprar_producto(self, producto_id: int, usuario_id: int):
        async with self._pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "UPDATE productos SET stock=stock-1 WHERE id=$1", producto_id
                )
                await conn.execute(
                    "INSERT INTO pedidos (producto_id, usuario_id) VALUES ($1, $2)",
                    producto_id, usuario_id,
                )


# ── 4. Mock para tests unitarios ─────────────────────────────────────────────

def make_storage_mock(**overrides):
    """
    En tests unitarios, usar esto en lugar de BD real.
    Los tests de integración (conftest_integracion.py) usan StorageEngine real.
    """
    defaults = {
        "crear": AsyncMock(return_value=1),
        "obtener": AsyncMock(return_value=Producto(1, "Test", 10.0, True, "A")),
        "listar_activos": AsyncMock(return_value=[]),
        "actualizar_precio": AsyncMock(return_value=True),
    }
    defaults.update(overrides)

    mock = MagicMock()
    for nombre, valor in defaults.items():
        setattr(mock, nombre, valor)
    return mock

# from unittest.mock import MagicMock, AsyncMock  # importar en tests
