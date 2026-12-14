# patron_funcion_pura.py — Separación lógica pura / coordinador con I/O
# Copiar como base para cualquier módulo nuevo
#
# Lección ApoPosSoft: esta separación permitió 2,048 tests unitarios que
# corrían en segundos sin BD real. La lógica de negocio es 100% testeable.
#
# Regla: si una función hace await → pertenece a la clase coordinadora.
#        si una función no hace I/O → debe ser función pura al nivel de módulo.

from dataclasses import dataclass
from typing import Optional


# ════════════════════════════════════════════════════════
# PARTE 1 — FUNCIONES PURAS (sin I/O, sin await, testables en ms)
# ════════════════════════════════════════════════════════

def calcular_pnl(lado: str, precio_entrada: float, precio_salida: float, tamaño: float) -> float:
    """
    Calcula el P&L de una posición.
    Pura: misma entrada → misma salida. Sin efectos secundarios.
    """
    if lado == "BUY":
        return (precio_salida - precio_entrada) * tamaño
    elif lado == "SELL":
        return (precio_entrada - precio_salida) * tamaño
    raise ValueError(f"Lado inválido: {lado!r}")


def verificar_stop_loss(lado: str, precio_actual: float, precio_stop: float) -> bool:
    """Retorna True si el stop loss fue tocado."""
    if lado == "BUY":
        return precio_actual <= precio_stop
    if lado == "SELL":
        return precio_actual >= precio_stop
    raise ValueError(f"Lado inválido: {lado!r}")


def calcular_tamaño_posicion(capital: float, confianza: float, pct_max: float = 0.20) -> float:
    """Kelly simplificado: tamaño = capital × pct_max × confianza."""
    tamaño = capital * pct_max * confianza
    return max(1.0, round(tamaño, 2))  # mínimo $1


def normalizar_id_externo(id_raw: str) -> str:
    """
    R9: no transformar IDs externos.
    Si empieza con '0x' es un hash hexadecimal → no uppercasear.
    Si es un símbolo de asset (BTC, ETH) → uppercasear.
    """
    if id_raw.startswith("0x") or id_raw.startswith("0X"):
        return id_raw  # preservar tal cual
    return id_raw.upper()


# ════════════════════════════════════════════════════════
# PARTE 2 — CLASE COORDINADORA (orquesta I/O + funciones puras)
# ════════════════════════════════════════════════════════

class GestorPosiciones:
    """
    Coordina: BD (storage) + caché (cache) + alertas (alerter).
    No contiene lógica de negocio propia — llama a las funciones puras.
    """

    def __init__(self, storage, cache, alerter=None):
        self._storage = storage
        self._cache = cache
        self._alerter = alerter

    async def abrir_posicion(self, token_id: str, lado: str, precio: float, capital: float, confianza: float) -> int:
        tamaño = calcular_tamaño_posicion(capital, confianza)
        stop = precio * 0.85 if lado == "BUY" else precio * 1.15

        id_posicion = await self._storage.crear_posicion(
            token_id=token_id,
            lado=lado,
            precio_entrada=precio,
            tamaño=tamaño,
            stop_loss=stop,
        )
        return id_posicion

    async def cerrar_posicion(self, id_posicion: int, precio_salida: float, razon: str) -> float:
        posicion = await self._storage.obtener_posicion(id_posicion)
        pnl = calcular_pnl(posicion["lado"], posicion["precio_entrada"], precio_salida, posicion["tamaño"])

        # R8: cierre + actualización de capital en una transacción
        await self._storage.cerrar_posicion_y_actualizar_capital(
            id_posicion=id_posicion,
            precio_salida=precio_salida,
            pnl=pnl,
            razon=razon,
        )
        return pnl

    async def revisar_stop_losses(self, token_id: str):
        precio_actual = await self._cache.get_precio(token_id)
        if precio_actual is None:
            return  # sin precio → no revisar, no crashear

        posiciones = await self._storage.listar_posiciones_abiertas(token_id)
        for pos in posiciones:
            if verificar_stop_loss(pos["lado"], precio_actual, pos["stop_loss"]):
                pnl = await self.cerrar_posicion(pos["id"], precio_actual, "stop_loss")
                if self._alerter:
                    await self._alerter.enviar(f"Stop loss ejecutado: PnL={pnl:.2f}")


# ════════════════════════════════════════════════════════
# PARTE 3 — TESTS UNITARIOS (solo las funciones puras, sin mocks de BD)
# ════════════════════════════════════════════════════════

# En tests/unit/test_gestor_posiciones.py:
#
# def test_pnl_buy_positivo():
#     assert calcular_pnl("BUY", 0.50, 0.70, 100.0) == pytest.approx(20.0)
#
# def test_pnl_sell_positivo():
#     assert calcular_pnl("SELL", 0.70, 0.50, 100.0) == pytest.approx(20.0)
#
# def test_stop_loss_buy_tocado():
#     assert verificar_stop_loss("BUY", precio_actual=0.40, precio_stop=0.42) is True
#
# def test_no_uppercasear_condition_id():
#     assert normalizar_id_externo("0xabc123") == "0xabc123"
#
# def test_uppercasear_asset():
#     assert normalizar_id_externo("btc") == "BTC"
