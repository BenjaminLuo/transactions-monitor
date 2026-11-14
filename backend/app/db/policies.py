"""Lazy-loaded, in-memory cached policy repository backed by MongoDB.

Policies are never loaded at import time or startup. Each policy is fetched from
MongoDB on first access for its `txn_type` (or `(txn_type, version)`) and kept
in memory so subsequent transactions reuse the cached copy without extra DB
round-trips.
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any

from app.db.client import get_db

_active_cache: dict[str, dict[str, Any]] = {}
_version_cache: dict[tuple[str, int], dict[str, Any]] = {}
_criterion_labels: dict[str, str] = {}
_all_active_loaded = False
_lock = asyncio.Lock()


def _index_policy(doc: dict[str, Any]) -> None:
    txn_type = str(doc["txn_type"]).strip().lower()
    version = int(doc.get("version", 1))
    stored = copy.deepcopy(doc)
    _version_cache[(txn_type, version)] = stored
    if stored.get("active"):
        _active_cache[txn_type] = stored
    for criterion in stored.get("criteria", []):
        cid = criterion.get("id")
        desc = criterion.get("description")
        if cid and desc:
            _criterion_labels.setdefault(cid, desc)


async def get_active_policy(
    txn_type: str, *, force_refresh: bool = False
) -> dict[str, Any] | None:
    """Return the active policy for `txn_type`, lazy-loading from MongoDB on cache miss."""
    if not txn_type:
        return None
    key = txn_type.strip().lower()
    if not force_refresh and key in _active_cache:
        return copy.deepcopy(_active_cache[key])

    async with _lock:
        if not force_refresh and key in _active_cache:
            return copy.deepcopy(_active_cache[key])
        doc = await get_db().policies.find_one(
            {"txn_type": key, "active": True}, {"_id": 0}
        )
        if doc is None:
            return None
        _index_policy(doc)
        return copy.deepcopy(doc)


async def get_policy_by_version(
    txn_type: str, version: int, *, force_refresh: bool = False
) -> dict[str, Any] | None:
    """Return a specific `(txn_type, version)` policy, lazy-loading from MongoDB on miss."""
    if not txn_type:
        return None
    key = (txn_type.strip().lower(), int(version))
    if not force_refresh and key in _version_cache:
        return copy.deepcopy(_version_cache[key])

    async with _lock:
        if not force_refresh and key in _version_cache:
            return copy.deepcopy(_version_cache[key])
        doc = await get_db().policies.find_one(
            {"txn_type": key[0], "version": key[1]}, {"_id": 0}
        )
        if doc is None:
            return None
        _index_policy(doc)
        return copy.deepcopy(doc)


async def get_active_policies(*, force_refresh: bool = False) -> list[dict[str, Any]]:
    """Return all active policies, lazy-loading from MongoDB once and caching."""
    global _all_active_loaded
    if not force_refresh and _all_active_loaded:
        return [copy.deepcopy(_active_cache[k]) for k in sorted(_active_cache)]

    async with _lock:
        if not force_refresh and _all_active_loaded:
            return [copy.deepcopy(_active_cache[k]) for k in sorted(_active_cache)]
        docs = (
            await get_db()
            .policies.find({"active": True}, {"_id": 0})
            .sort("txn_type", 1)
            .to_list(length=100)
        )
        for doc in docs:
            _index_policy(doc)
        _all_active_loaded = True
        return [copy.deepcopy(_active_cache[k]) for k in sorted(_active_cache)]


def get_cached_criterion_label(criterion_id: str, fallback: str = "") -> str:
    """Return a criterion description from already-cached MongoDB policies."""
    return _criterion_labels.get(criterion_id, fallback or criterion_id)


def invalidate_policy_cache(txn_type: str | None = None) -> None:
    """Clear cached policies (for a single `txn_type` or all)."""
    global _all_active_loaded
    if txn_type is None:
        _active_cache.clear()
        _version_cache.clear()
        _criterion_labels.clear()
        _all_active_loaded = False
        return

    key = txn_type.strip().lower()
    _active_cache.pop(key, None)
    for k in [vk for vk in _version_cache if vk[0] == key]:
        _version_cache.pop(k, None)
    _all_active_loaded = False
