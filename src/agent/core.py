from __future__ import annotations

import json
from typing import Any, Dict, List

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - optional dependency fallback
    OpenAI = None

from src.agent.prompts import SQL_FIX_PROMPT, SQL_GENERATION_PROMPT
from src.agent.query_rewriter import rewrite_query
from src.config import get_settings
from src.mcp_server.tools import SQLExecutorTools


class Text2SQLAgent:
    def __init__(self, sql_tools: SQLExecutorTools | None = None) -> None:
        self.settings = get_settings()
        self.sql_tools = sql_tools or SQLExecutorTools()
        self._client = None
        if OpenAI is not None and self.settings.openai_api_key and self.settings.openai_api_base:
            self._client = OpenAI(api_key=self.settings.openai_api_key, base_url=self.settings.openai_api_base)

    def _llm(self, prompt: str) -> str:
        if self._client is None:
            return ""
        resp = self._client.chat.completions.create(
            model=self.settings.default_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return (resp.choices[0].message.content or "").strip()

    def _fallback_generate_sql(self, question: str, schema: Dict[str, Any]) -> str:
        tables = list(schema.get("tables", {}).keys())
        table = tables[0] if tables else "goods"
        q = question.lower()
        if "总数" in question or "count" in q:
            return f"SELECT COUNT(*) AS total_count FROM {table}"
        if "价格" in question and ("低于" in question or "<" in question):
            return f"SELECT * FROM {table} WHERE price < 5"
        return f"SELECT * FROM {table}"

    def _generate_sql(self, question: str) -> str:
        schema = self.sql_tools.get_schema()
        schema_text = self.sql_tools.get_schema_text()
        prompt = SQL_GENERATION_PROMPT.format(schema=schema_text, question=question)
        sql = self._llm(prompt)
        if sql:
            return sql.strip("` \n")
        return self._fallback_generate_sql(question, schema)

    def _fix_sql(self, sql: str, error: str, history: List[Dict[str, Any]]) -> str:
        schema_text = self.sql_tools.get_schema_text()
        prompt = SQL_FIX_PROMPT.format(
            schema=schema_text,
            history=json.dumps(history, ensure_ascii=False),
            sql=sql,
            error=error,
        )
        repaired = self._llm(prompt)
        return repaired.strip("` \n") if repaired else sql

    def chat(self, question: str, auto_fix: bool = True) -> Dict[str, Any]:
        rewritten = rewrite_query(question, enable=self.settings.enable_query_rewrite)
        sql = self._generate_sql(rewritten)

        fix_history: List[Dict[str, Any]] = []
        result = self.sql_tools.execute_sql(sql)
        attempts = 0
        while auto_fix and not result.get("success") and attempts < 3:
            attempts += 1
            fix_history.append({"attempt": attempts, "sql": sql, "error": result.get("error", "")})
            sql = self._fix_sql(sql, result.get("error", ""), fix_history)
            result = self.sql_tools.execute_sql(sql)

        return {
            "question": question,
            "rewritten_question": rewritten,
            "sql": sql,
            "result": result,
            "success": bool(result.get("success")),
            "fix_info": {
                "attempts": attempts,
                "history": fix_history,
                "final_success": bool(result.get("success")),
            },
        }
