"""Consultas HTTP a servicios externos: reintento y memoria."""

import functools
import threading
import time

import httpx


def get(url: str, *, params=None, timeout: float = 20, attempts: int = 2) -> httpx.Response:
    """GET que reintenta una vez si falla la red o el servidor responde 5xx o 429."""
    for attempt in range(attempts):
        try:
            response = httpx.get(url, params=params, timeout=timeout)
            if response.status_code < 500 and response.status_code != 429:
                response.raise_for_status()
                return response
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            if error.response.status_code < 500 and error.response.status_code != 429:
                raise
            if attempt == attempts - 1:
                raise
        except httpx.HTTPError:
            if attempt == attempts - 1:
                raise
    raise RuntimeError("unreachable")


def cached(failure_ttl: float = 300, maxsize: int = 512):
    """Guarda en memoria lo que devuelve una consulta externa.

    Los resultados buenos quedan hasta reiniciar; los fallos (None) solo `failure_ttl` segundos,
    para no esperar de nuevo a un servicio caído pero volver a probar al rato.
    """
    def decorator(function):
        store: dict = {}
        lock = threading.Lock()

        @functools.wraps(function)
        def wrapper(*args):
            now = time.monotonic()
            with lock:
                hit = store.get(args)
            if hit and (hit[1] is None or hit[1] > now):
                return hit[0]
            value = function(*args)
            with lock:
                if len(store) >= maxsize:
                    store.pop(next(iter(store)))
                store[args] = (value, None if value is not None else now + failure_ttl)
            return value

        wrapper.cache_clear = store.clear
        return wrapper
    return decorator
