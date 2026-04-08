from __future__ import annotations

import ast
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List

from src.config import get_settings
from src.mcp_server.sql_security import SQLSecurityConfig, ensure_limit, validate_sql
from src.rag.pipeline import RagKgPipeline


class SQLExecutorTools:
    def __init__(
        self,
        database_dir: str | None = None,
        default_database: str | None = None,
        allow_write: bool | None = None,
        max_rows: int | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self.database_dir = Path(database_dir or settings.database_dir)
        self.database_dir.mkdir(parents=True, exist_ok=True)
        self.default_database = default_database or settings.default_database
        self.timeout_seconds = timeout_seconds or settings.sql_timeout_seconds
        self.security = SQLSecurityConfig(
            allow_write=settings.sql_allow_write if allow_write is None else allow_write,
            max_rows=settings.sql_max_rows if max_rows is None else max_rows,
        )
        self.current_database = self._resolve_db(self.default_database)
        self._ensure_default_database()

    def _resolve_db(self, db_name: str) -> Path:
        if db_name.endswith(".db"):
            return self.database_dir / db_name
        return self.database_dir / f"{db_name}.db"

    def _ensure_default_database(self) -> None:
        if self.current_database.exists():
            return
        conn = sqlite3.connect(self.current_database)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS goods (id INTEGER PRIMARY KEY, name TEXT, price REAL, category TEXT)"
            )
            conn.executemany(
                "INSERT INTO goods(name, price, category) VALUES (?, ?, ?)",
                [
                    ("面包", 4.5, "食品"),
                    ("牛奶", 6.0, "饮料"),
                    ("苹果", 3.2, "水果"),
                    ("咖啡", 18.0, "饮料"),
                ],
            )
            conn.commit()
        finally:
            conn.close()

    def list_databases(self) -> Dict[str, Any]:
        dbs = sorted(p.name for p in self.database_dir.glob("*.db"))
        return {"databases": dbs, "current": self.current_database.name}

    def switch_database(self, db_name: str) -> Dict[str, Any]:
        target = self._resolve_db(db_name)
        if not target.exists():
            return {"success": False, "error": f"数据库不存在: {target.name}"}
        self.current_database = target
        return {"success": True, "current": self.current_database.name}

    def get_schema(self) -> Dict[str, Any]:
        conn = sqlite3.connect(self.current_database, timeout=self.timeout_seconds)
        try:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            tables: Dict[str, Any] = {}
            for (table_name,) in rows:
                cols = conn.execute(f"PRAGMA table_info('{table_name}')").fetchall()
                tables[table_name] = [
                    {"name": c[1], "type": c[2], "notnull": bool(c[3]), "pk": bool(c[5])}
                    for c in cols
                ]
            return {"database": self.current_database.name, "tables": tables}
        finally:
            conn.close()

    def get_schema_text(self) -> str:
        schema = self.get_schema()
        lines: List[str] = [f"Database: {schema['database']}"]
        tables = schema.get("tables", {})
        for table, cols in tables.items():
            cols_str = ", ".join(f"{c['name']}({c['type']})" for c in cols)
            lines.append(f"- {table}: {cols_str}")
        return "\n".join(lines)

    def execute_sql(self, sql: str) -> Dict[str, Any]:
        ok, reason = validate_sql(sql, self.security)
        if not ok:
            return {"success": False, "sql": sql, "error": reason}

        sql_limited = ensure_limit(sql, self.security.max_rows)
        conn = sqlite3.connect(self.current_database, timeout=self.timeout_seconds)
        conn.row_factory = sqlite3.Row
        started = time.perf_counter()
        try:
            cur = conn.execute(sql_limited)
            if cur.description is None:
                if self.security.allow_write:
                    conn.commit()
                return {"success": True, "sql": sql_limited, "rows": [], "row_count": 0, "columns": []}
            rows = [dict(r) for r in cur.fetchall()]
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            columns = [d[0] for d in cur.description]
            return {
                "success": True,
                "sql": sql_limited,
                "rows": rows,
                "row_count": len(rows),
                "columns": columns,
                "elapsed_ms": elapsed_ms,
            }
        except Exception as exc:
            return {"success": False, "sql": sql_limited, "error": str(exc)}
        finally:
            conn.close()


class CalculatorTools:
    _ALLOWED_NODES = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.Mod,
        ast.USub,
        ast.Constant,
    )

    def calculate(self, expression: str) -> Dict[str, Any]:
        try:
            expr = expression.replace("%", "/100")
            tree = ast.parse(expr, mode="eval")
            for node in ast.walk(tree):
                if not isinstance(node, self._ALLOWED_NODES):
                    return {"success": False, "error": f"不支持的表达式节点: {type(node).__name__}"}
            value = eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, {})
            return {"success": True, "expression": expression, "result": value}
        except Exception as exc:
            return {"success": False, "error": f"表达式解析失败: {exc}"}


class DocumentTools:
    def read_file(self, path: str) -> Dict[str, Any]:
        p = Path(path)
        if not p.exists():
            return {"success": False, "error": f"文件不存在: {path}"}
        return {"success": True, "path": str(p), "content": p.read_text(encoding="utf-8")}

    def write_file(self, path: str, content: str, append: bool = False) -> Dict[str, Any]:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with p.open(mode, encoding="utf-8") as f:
            f.write(content)
        return {"success": True, "path": str(p), "bytes": len(content.encode("utf-8")), "append": append}

    def edit_file(self, path: str, old_text: str, new_text: str) -> Dict[str, Any]:
        p = Path(path)
        if not p.exists():
            return {"success": False, "error": f"文件不存在: {path}"}
        text = p.read_text(encoding="utf-8")
        if old_text not in text:
            return {"success": False, "error": "未找到待替换文本"}
        updated = text.replace(old_text, new_text)
        p.write_text(updated, encoding="utf-8")
        return {"success": True, "path": str(p)}


class RAGTools:
    def __init__(self) -> None:
        self.pipeline = RagKgPipeline()

    def rag_query(self, question: str) -> Dict[str, Any]:
        return self.pipeline.query(question)

    def rag_stats(self) -> Dict[str, Any]:
        return self.pipeline.stats()
