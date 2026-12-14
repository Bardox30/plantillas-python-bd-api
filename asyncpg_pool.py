# asyncpg_pool.py — Configuración del pool de conexiones
# Copiar a src/storage/pool.py o directamente en main.py
#
# Lección ApoPosSoft: sin command_timeout, un query colgado paraliza todo el proceso.

import asyncpg
from contextlib import asynccontextmanager


async def crear_pool(dsn: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        dsn,
        min_size=2,
        max_size=10,
        command_timeout=15.0,       # R3: obligatorio — mata queries colgados
        max_inactive_connection_lifetime=300.0,  # recicla conexiones inactivas
    )


# ── Uso en main.py con FastAPI ───────────────────────────────────────────────

from fastapi import FastAPI
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await crear_pool("postgresql://user:pass@localhost/db")
    app.state.pool = pool
    yield
    await pool.close()

app = FastAPI(lifespan=lifespan)


# ── Uso en main.py con asyncio puro ─────────────────────────────────────────

import asyncio

async def main():
    pool = await crear_pool("postgresql://user:pass@localhost/db")
    try:
        # ... tu lógica aquí
        pass
    finally:
        await pool.close()

if __name__ == "__main__":
    asyncio.run(main())


# ── Transacción atómica (R8) ─────────────────────────────────────────────────

async def operacion_atomica(pool: asyncpg.Pool, id_: int, nuevo_valor: float):
    """
    Si se modifican >1 tabla en la misma operación, usar transacción.
    Lección ApoPosSoft: close_trade + update_capital no eran atómicos → inconsistencias.
    """
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("UPDATE tabla_a SET valor=$1 WHERE id=$2", nuevo_valor, id_)
            await conn.execute("UPDATE tabla_b SET actualizado=NOW() WHERE ref_id=$1", id_)
            # Si cualquiera falla → rollback automático de ambas
