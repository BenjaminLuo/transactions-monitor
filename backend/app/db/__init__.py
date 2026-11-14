"""DB lane: connection, audit chain, policy gate. See docs/plan-db.md."""

from app.db.client import COLLECTIONS, close_client, get_client, get_db, ping
from app.db.policies import (
    get_active_policies,
    get_active_policy,
    get_cached_criterion_label,
    get_policy_by_version,
    invalidate_policy_cache,
)

__all__ = [
    "COLLECTIONS",
    "close_client",
    "get_active_policies",
    "get_active_policy",
    "get_cached_criterion_label",
    "get_client",
    "get_db",
    "get_policy_by_version",
    "invalidate_policy_cache",
    "ping",
]
