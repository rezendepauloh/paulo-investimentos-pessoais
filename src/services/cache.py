# -*- coding: utf-8 -*-
"""
Cache TTL e de recursos em memória, 100% Python puro e thread-safe.

Substitui `@st.cache_data` e `@st.cache_resource` na camada `src/services/`,
permitindo o uso independente tanto no Streamlit quanto na API FastAPI e em
scripts/testes sem dependência de framework de UI.
"""
from __future__ import annotations

import copy
import datetime
import functools
import hashlib
import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd


_REGISTRY_LOCK = threading.RLock()
_DATA_CACHE_REGISTRIES: List[Callable[[], None]] = []
_RESOURCE_CACHE_REGISTRIES: List[Callable[[], None]] = []
_CACHE_INSPECTORS: Dict[str, Callable[[], Dict[str, Any]]] = {}


def _freeze_value(value: Any) -> Any:
    """Converte argumentos arbitrários (incluindo DataFrames/Series/dicts/lists) em chaves hasháveis determinísticas."""
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return (type(value).__qualname__, value)

    if isinstance(value, (datetime.date, datetime.datetime, pd.Timestamp)):
        return (type(value).__qualname__, value.isoformat())

    if isinstance(value, pd.DataFrame):
        hasher = hashlib.sha256()
        hasher.update(repr(list(value.columns)).encode("utf-8"))
        hasher.update(repr([str(dt) for dt in value.dtypes]).encode("utf-8"))
        hasher.update(repr(value.shape).encode("utf-8"))
        try:
            row_hashes = pd.util.hash_pandas_object(value, index=True).to_numpy()
            hasher.update(row_hashes.tobytes())
        except TypeError:
            hasher.update(value.to_json(orient="split", date_format="iso").encode("utf-8"))
        return ("DataFrame", hasher.hexdigest())

    if isinstance(value, pd.Series):
        hasher = hashlib.sha256()
        hasher.update(repr(value.name).encode("utf-8"))
        hasher.update(str(value.dtype).encode("utf-8"))
        try:
            row_hashes = pd.util.hash_pandas_object(value, index=True).to_numpy()
            hasher.update(row_hashes.tobytes())
        except TypeError:
            hasher.update(value.to_json(orient="split", date_format="iso").encode("utf-8"))
        return ("Series", hasher.hexdigest())

    if isinstance(value, (list, tuple)):
        return (type(value).__qualname__, tuple(_freeze_value(v) for v in value))

    if isinstance(value, (set, frozenset)):
        frozen_items = tuple(sorted((_freeze_value(v) for v in value), key=repr))
        return (type(value).__qualname__, frozen_items)

    if isinstance(value, dict):
        frozen_items = tuple(
            sorted(((_freeze_value(k), _freeze_value(v)) for k, v in value.items()), key=lambda kv: repr(kv[0]))
        )
        return ("dict", frozen_items)

    try:
        hash(value)
        return (type(value).__qualname__, value)
    except TypeError:
        return (type(value).__qualname__, repr(value))


def _make_cache_key(args: Tuple[Any, ...], kwargs: Dict[str, Any]) -> Tuple[Any, ...]:
    frozen_args = tuple(_freeze_value(a) for a in args)
    frozen_kwargs = tuple(
        sorted(((k, _freeze_value(v)) for k, v in kwargs.items()), key=lambda kv: kv[0])
    )
    return (frozen_args, frozen_kwargs)


def _clone_if_mutable(result: Any) -> Any:
    """Clona estruturas de dados mutáveis comuns para evitar corrupção do cache pelo chamador."""
    if isinstance(result, (pd.DataFrame, pd.Series)):
        return result.copy(deep=True)
    if isinstance(result, (dict, list, set)):
        return copy.deepcopy(result)
    return result


def _build_cache_decorator(
    *,
    ttl: Optional[float],
    maxsize: int,
    copy_result: bool,
    registry: List[Callable[[], None]],
    kind: str,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        store: "OrderedDict[Tuple[Any, ...], Tuple[float, Any]]" = OrderedDict()
        lock = threading.RLock()
        stats = {"hits": 0, "misses": 0}
        func_qualname = f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _make_cache_key(args, kwargs)
            now = time.monotonic()

            with lock:
                entry = store.get(key)
                if entry is not None:
                    created_at, cached_val = entry
                    if ttl is None or (now - created_at) < ttl:
                        store.move_to_end(key)
                        stats["hits"] += 1
                        return _clone_if_mutable(cached_val) if copy_result else cached_val
                    del store[key]
                stats["misses"] += 1

            result = func(*args, **kwargs)

            with lock:
                store[key] = (time.monotonic(), _clone_if_mutable(result) if copy_result else result)
                store.move_to_end(key)
                while len(store) > maxsize:
                    store.popitem(last=False)

            return _clone_if_mutable(result) if copy_result else result

        def clear() -> None:
            with lock:
                store.clear()

        def cache_info() -> Dict[str, Any]:
            with lock:
                return {
                    "kind": kind,
                    "hits": stats["hits"],
                    "misses": stats["misses"],
                    "currsize": len(store),
                    "maxsize": maxsize,
                    "ttl": ttl,
                }

        wrapper.clear = clear  # type: ignore[attr-defined]
        wrapper.cache_info = cache_info  # type: ignore[attr-defined]

        with _REGISTRY_LOCK:
            registry.append(clear)
            _CACHE_INSPECTORS[func_qualname] = cache_info

        return wrapper

    return decorator


def ttl_cache(
    ttl: Optional[float] = 600,
    maxsize: int = 128,
    copy_result: bool = True,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Decorador de cache de dados em memória com TTL e isolamento por cópia.
    Substitui `@st.cache_data` na camada de serviços.
    """
    return _build_cache_decorator(
        ttl=ttl,
        maxsize=maxsize,
        copy_result=copy_result,
        registry=_DATA_CACHE_REGISTRIES,
        kind="data",
    )


def resource_cache(
    ttl: Optional[float] = None,
    maxsize: int = 32,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Decorador de cache de recursos/clientes singleton (sem cópia profunda).
    Substitui `@st.cache_resource` na camada de serviços.
    """
    return _build_cache_decorator(
        ttl=ttl,
        maxsize=maxsize,
        copy_result=False,
        registry=_RESOURCE_CACHE_REGISTRIES,
        kind="resource",
    )


def clear_data_caches() -> None:
    """Limpa todas as funções decoradas com `@ttl_cache`."""
    with _REGISTRY_LOCK:
        clear_fns = list(_DATA_CACHE_REGISTRIES)
    for fn in clear_fns:
        fn()


def clear_resource_caches() -> None:
    """Limpa todas as funções decoradas com `@resource_cache`."""
    with _REGISTRY_LOCK:
        clear_fns = list(_RESOURCE_CACHE_REGISTRIES)
    for fn in clear_fns:
        fn()


def clear_all_caches() -> None:
    """Limpa todos os caches de dados e de recursos registrados na camada de serviços."""
    clear_data_caches()
    clear_resource_caches()


def get_cache_stats() -> Dict[str, Dict[str, Any]]:
    """Retorna métricas atuais (hits, misses, tamanho, ttl) de todos os caches registrados."""
    with _REGISTRY_LOCK:
        inspectors = dict(_CACHE_INSPECTORS)
    return {name: fn() for name, fn in inspectors.items()}
