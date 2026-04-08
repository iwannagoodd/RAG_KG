from __future__ import annotations

import json
import re
from typing import Any, Dict, List

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - optional dependency fallback
    OpenAI = None

from src.agent.core import Text2SQLAgent
from src.agent.prompts import UNIFIED_SYSTEM_PROMPT
from src.agent.query_rewriter import rewrite_query
from src.agent.tools import TOOL_DEFINITIONS, parse_tool_arguments
from src.config import get_settings
from src.mcp_server.tools import CalculatorTools, DocumentTools, RAGTools, SQLExecutorTools


class UnifiedAgent:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.sql_tools = SQLExecutorTools()
        self.rag_tools = RAGTools()
        self.calc_tools = CalculatorTools()
        self.doc_tools = DocumentTools()
        self.text2sql_agent = Text2SQLAgent(self.sql_tools)

        self._client = None
        if OpenAI is not None and self.settings.openai_api_base and self.settings.openai_api_key:
            self._client = OpenAI(api_key=self.settings.openai_api_key, base_url=self.settings.openai_api_base)

    def _run_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "list_databases":
            return self.sql_tools.list_databases()
        if name == "switch_database":
            return self.sql_tools.switch_database(args.get("db_name", ""))
        if name == "get_schema":
            return self.sql_tools.get_schema()
        if name == "execute_sql":
            return self.sql_tools.execute_sql(args.get("sql", ""))
        if name == "rag_query":
            return self.rag_tools.rag_query(args.get("question", ""))
        if name == "calculate":
            return self.calc_tools.calculate(args.get("expression", ""))
        if name == "read_file":
            return self.doc_tools.read_file(args.get("path", ""))
        if name == "write_file":
            return self.doc_tools.write_file(
                args.get("path", ""),
                args.get("content", ""),
                bool(args.get("append", False)),
            )
        if name == "edit_file":
            return self.doc_tools.edit_file(
                args.get("path", ""),
                args.get("old_text", ""),
                args.get("new_text", ""),
            )
        return {"success": False, "error": f"未知工具: {name}"}

    def _heuristic(self, question: str) -> Dict[str, Any]:
        q = question.strip()
        q_low = q.lower()

        expr_match = re.search(r"([0-9\.\s\+\-\*\/\(\)%]+)", q)
        if expr_match and any(op in expr_match.group(1) for op in "+-*/%"):
            expr = expr_match.group(1).strip()
            result = self.calc_tools.calculate(expr)
            return {"answer": str(result), "tools_used": [{"name": "calculate", "result": result}]}

        read_match = re.search(r"(?:读取|read)\s+([^\s]+)", q, flags=re.IGNORECASE)
        if read_match:
            path = read_match.group(1)
            result = self.doc_tools.read_file(path)
            return {"answer": str(result), "tools_used": [{"name": "read_file", "result": result}]}

        write_match = re.search(r"(?:写入|保存到|write)\s+([^\s]+)", q, flags=re.IGNORECASE)
        if write_match:
            path = write_match.group(1)
            result = self.doc_tools.write_file(path, q)
            return {"answer": str(result), "tools_used": [{"name": "write_file", "result": result}]}

        sql_intent_keywords = [
            "sql",
            "数据库",
            "表",
            "count",
            "query",
            "select",
            "database",
            "table",
            "price",
            "goods",
            "product",
            "products",
            "order",
            "orders",
            "统计",
            "查询",
            "找出",
            "列出",
            "总数",
            "数量",
            "多少",
            "价格",
            "商品",
            "订单",
            "销售",
            "筛选",
            "分组",
            "排序",
        ]
        has_comparison = bool(re.search(r"(>=|<=|>|<|=)\s*\d+", q_low))
        if any(k in q_low for k in sql_intent_keywords) or has_comparison:
            sql_result = self.text2sql_agent.chat(q, auto_fix=True)
            return {"answer": json.dumps(sql_result, ensure_ascii=False), "tools_used": [{"name": "text2sql", "result": sql_result}]}

        rag = self.rag_tools.rag_query(q)
        return {"answer": rag.get("answer", ""), "tools_used": [{"name": "rag_query", "result": rag}]}

    def _function_calling(self, question: str, history: List[Dict[str, str]] | None = None) -> Dict[str, Any]:
        if self._client is None:
            return self._heuristic(question)

        rewritten = rewrite_query(question, history=history, enable=self.settings.enable_query_rewrite)
        messages: List[Dict[str, Any]] = [{"role": "system", "content": UNIFIED_SYSTEM_PROMPT}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": rewritten})

        tool_trace: List[Dict[str, Any]] = []
        for _ in range(self.settings.function_call_max_steps):
            resp = self._client.chat.completions.create(
                model=self.settings.default_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0,
            )
            msg = resp.choices[0].message
            if not msg.tool_calls:
                return {"answer": msg.content or "", "tools_used": tool_trace, "rewritten_question": rewritten}

            assistant_message = {"role": "assistant", "content": msg.content or "", "tool_calls": []}
            for tc in msg.tool_calls:
                assistant_message["tool_calls"].append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                )
            messages.append(assistant_message)

            for tc in msg.tool_calls:
                args = parse_tool_arguments(tc.function.arguments)
                result = self._run_tool(tc.function.name, args)
                tool_trace.append({"name": tc.function.name, "arguments": args, "result": result})
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.function.name,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        return {"answer": "达到最大工具调用步数，已停止。", "tools_used": tool_trace, "rewritten_question": rewritten}

    def chat(self, question: str, history: List[Dict[str, str]] | None = None) -> Dict[str, Any]:
        return self._function_calling(question, history=history)
