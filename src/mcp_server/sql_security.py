from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class SQLSecurityConfig:
    allow_write: bool = False
    max_rows: int = 1000


_DANGEROUS = {"drop", "alter", "create", "truncate", "grant", "revoke", "attach", "detach", "pragma"}
_WRITE = {"insert", "update", "delete", "replace"}
_READ = {"select", "with"}
_SYSTEM_TABLE_PATTERNS = [r"\bsqlite_master\b", r"\binformation_schema\b", r"\bpg_catalog\b"]


def _first_keyword(sql: str) -> str:
    m = re.search(r"^\s*([a-zA-Z_]+)", sql)
    return m.group(1).lower() if m else ""


def _has_multi_statement(sql: str) -> bool:
    normalized = sql.strip()
    if normalized.endswith(";"):
        normalized = normalized[:-1]
    return ";" in normalized


def validate_sql(sql: str, config: SQLSecurityConfig) -> Tuple[bool, str]:
    s = sql.strip()
    if not s:
        return False, "SQL 不能为空"

    lower = s.lower()
    if "--" in lower or "/*" in lower or "*/" in lower:
        return False, "SQL 包含注释，已拒绝执行"

    if _has_multi_statement(s):
        return False, "禁止执行多语句 SQL"

    for keyword in _DANGEROUS:
        if re.search(rf"\b{keyword}\b", lower):
            return False, f"包含危险操作 `{keyword}`，已拒绝"

    for pat in _SYSTEM_TABLE_PATTERNS:
        if re.search(pat, lower):
            return False, "禁止访问系统表"

    first = _first_keyword(s)
    if first in _WRITE and not config.allow_write:
        return False, "当前是只读模式，禁止写操作"
    if first not in _READ and not (config.allow_write and first in _WRITE):
        return False, f"不允许的 SQL 类型：{first or 'UNKNOWN'}"
    return True, "ok"


def ensure_limit(sql: str, max_rows: int) -> str:
    lower = sql.lower()
    if " limit " in lower or lower.strip().endswith(" limit"):
        return sql
    return f"{sql.rstrip().rstrip(';')} LIMIT {max_rows}"

