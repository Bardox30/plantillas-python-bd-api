# websocket_con_filtro.py — WebSocket con filtro de tokens no suscritos
# Copiar a src/collector/websocket_client.py
#
# Lección ApoPosSoft: el WS de Polymarket enviaba ticks de CUALQUIER token
# activo en la plataforma, no solo los suscritos. Sin filtro → 9,424 FK violations.
# Solución: verificar que el token existe en nuestra BD antes de guardarlo.

import asyncio
import json
import logging
from collections import deque

import websockets

logger = logging.getLogger(__name__)


class ColectorWebSocket:
    def __init__(self, url: str, storage, buffer):
        self._url = url
        self._storage = storage
        self._buffer = buffer
        self._tokens_suscritos: set[str] = set()  # caché local de tokens válidos

    async def _refrescar_tokens(self):
        """Carga desde BD los tokens que sí queremos procesar."""
        tokens = await self._storage.listar_token_ids_activos()
        self._tokens_suscritos = set(tokens)
        logger.info(f"Tokens suscritos: {len(self._tokens_suscritos)}")

    def _es_token_valido(self, token_id: str) -> bool:
        """
        R2: filtrar datos externos antes de insertar.
        Si el token no está en nuestra BD → descartar silenciosamente.
        """
        return token_id in self._tokens_suscritos

    def _parsear_tick(self, mensaje: str) -> list[dict]:
        """Convierte el mensaje raw del WS en lista de ticks normalizados."""
        try:
            data = json.loads(mensaje)
        except json.JSONDecodeError:
            return []

        ticks = []
        for item in data.get("data", []):
            token_id = item.get("asset_id") or item.get("token_id")
            precio = item.get("price")
            if token_id and precio is not None:
                ticks.append({
                    "token_id": token_id,
                    "price": float(precio),
                    "ts": item.get("timestamp"),
                })
        return ticks

    async def run(self):
        """Loop principal con reconexión automática y backoff exponencial."""
        await self._refrescar_tokens()
        delay = 1.0

        while True:
            try:
                async with websockets.connect(self._url, ping_interval=30) as ws:
                    await self._suscribir(ws)
                    delay = 1.0  # reset backoff al conectar bien
                    logger.info("WebSocket conectado")

                    async for mensaje in ws:
                        ticks = self._parsear_tick(mensaje)
                        for tick in ticks:
                            # ← EL FILTRO CLAVE (R2)
                            if not self._es_token_valido(tick["token_id"]):
                                continue  # descartar silenciosamente, sin error
                            self._buffer.agregar(tick)

            except websockets.ConnectionClosed:
                logger.warning(f"WS desconectado — reconectando en {delay}s")
            except Exception as e:
                logger.error(f"WS error: {e} — reconectando en {delay}s")

            await asyncio.sleep(delay)
            delay = min(delay * 2, 60.0)  # backoff: 1s, 2s, 4s... máx 60s

            # Refrescar tokens al reconectar — pueden haber cambiado
            await self._refrescar_tokens()

    async def _suscribir(self, ws):
        """Enviar mensaje de suscripción con los tokens activos."""
        if not self._tokens_suscritos:
            return
        payload = {
            "type": "subscribe",
            "channel": "price",
            "assets_ids": list(self._tokens_suscritos),
        }
        await ws.send(json.dumps(payload))


# ── TickBuffer simple ────────────────────────────────────────────────────────

class TickBuffer:
    """
    Buffer en memoria con flush periódico a BD.
    Evita una query por tick (puede ser cientos por segundo).
    Si la BD falla, guarda en disco como backup.
    """

    def __init__(self, storage, flush_interval: float = 5.0, backup_path: str = "/tmp/ticks_backup.jsonl"):
        self._storage = storage
        self._flush_interval = flush_interval
        self._backup_path = backup_path
        self._buffer: deque[dict] = deque(maxlen=10_000)
        self._observers: list = []

    def agregar(self, tick: dict):
        self._buffer.append(tick)
        for observer in self._observers:
            try:
                observer(tick)
            except Exception as e:
                logger.error(f"Observer error: {e}")

    def add_observer(self, fn):
        self._observers.append(fn)

    async def run_periodic_flush(self):
        while True:
            await asyncio.sleep(self._flush_interval)
            await self._flush()

    async def _flush(self):
        if not self._buffer:
            return
        ticks = list(self._buffer)
        self._buffer.clear()
        try:
            await self._storage.insertar_ticks_bulk(ticks)
        except Exception as e:
            logger.error(f"Flush BD fallido: {e} — guardando en disco")
            with open(self._backup_path, "a") as f:
                for tick in ticks:
                    f.write(json.dumps(tick) + "\n")
