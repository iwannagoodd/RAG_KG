from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import AsyncIterator, Iterable, List

from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_openai.chat_models import ChatOpenAI

from config import openai_config, tongyi_config
from graph_database import GraphData
from prompt import (
    ANSWER_GENERATION_PROMPT_HUMAN,
    ANSWER_GENERATION_PROMPT_SYSTEM,
    CYPHER_GENERATION_PROMPT,
    REWRITE_QUERY_PROMPT,
    TO_FORMAT_PROMPT,
)


LOCAL_KG_TEST_MODE = os.getenv("LOCAL_KG_TEST_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class _Chunk:
    content: str


class _SimpleMemory:
    def __init__(self, k: int = 5) -> None:
        self.k = k
        self._pairs: List[tuple[str, str]] = []

    def add(self, user: str, assistant: str) -> None:
        self._pairs.append((user, assistant))
        if len(self._pairs) > self.k:
            self._pairs = self._pairs[-self.k :]

    def to_history_text(self) -> str:
        lines = []
        for u, a in self._pairs:
            lines.append(f"Human: {u}")
            lines.append(f"AI: {a}")
        return "\n".join(lines)

    def as_dict(self) -> dict:
        return {"history": self.to_history_text()}


def _split_chunks(text: str, size: int = 24) -> Iterable[_Chunk]:
    for i in range(0, len(text), size):
        yield _Chunk(content=text[i : i + size])


def _build_openai_llm() -> ChatOpenAI | None:
    if not openai_config.OPENAI_API_KEY or not openai_config.base_url:
        return None
    return ChatOpenAI(
        api_key=openai_config.OPENAI_API_KEY,
        model=openai_config.model,
        base_url=openai_config.base_url,
    )


def _build_default_llm():
    if tongyi_config.DASHSCOPE_API_KEY:
        return ChatTongyi(api_key=tongyi_config.DASHSCOPE_API_KEY)
    return _build_openai_llm()


def _invoke_text(llm, prompt_text: str) -> str:
    res = llm.invoke(prompt_text)
    return getattr(res, "content", str(res))


def _extract_name(query: str) -> str | None:
    patterns = [
        r"([A-Za-z][A-Za-z0-9_-]{1,30})\s*(?:在|于).*?(?:工作|任职)",
        r"(?:谁是|查询)\s*([A-Za-z][A-Za-z0-9_-]{1,30})\s*(?:的同事|同事)",
        r"(?:员工|同事)\s*([A-Za-z][A-Za-z0-9_-]{1,30})",
    ]
    for pat in patterns:
        m = re.search(pat, query, flags=re.IGNORECASE)
        if m:
            return m.group(1)
    return None


def _escape_single_quote(value: str) -> str:
    return value.replace("'", "\\'")


class QueryRewriter:
    def __init__(self):
        self._local_mode = LOCAL_KG_TEST_MODE
        self._llm = _build_openai_llm() if not self._local_mode else None

    def rewrite_query(self, query: str, history: str):
        if self._local_mode or self._llm is None:
            return query
        prompt = REWRITE_QUERY_PROMPT.replace("{history}", history).replace("{query}", query)
        try:
            out = _invoke_text(self._llm, prompt).strip()
            return out or query
        except Exception:
            return query


class CypherGenerator:
    def __init__(self, limit=10):
        self._limit = limit
        self._local_mode = LOCAL_KG_TEST_MODE
        self._llm = _build_openai_llm() if not self._local_mode else None

    def generate_cyphers(self, query):
        if self._local_mode:
            return self._generate_local_cyphers(query)

        if self._llm is None:
            return []
        try:
            prompt = CYPHER_GENERATION_PROMPT.replace("{query}", query).replace("{limit}", str(self._limit))
            res = _invoke_text(self._llm, prompt)
        except Exception:
            return []
        if res.count("RETURN") == 0:
            return []
        res = res.replace("`", "")
        return [q.strip() for q in res.split("***") if q.strip()]

    def change_limit(self, limit: int):
        self._limit = limit

    def _generate_local_cyphers(self, query: str) -> List[str]:
        q = query.strip()
        q_low = q.lower()
        lim = self._limit

        if ("谁" in q and "工作" in q) or ("who" in q_low and "work" in q_low):
            return [
                f"MATCH (p:Person)-[:WORKS_AT]->(c:Company) RETURN p.name AS person, c.name AS company LIMIT {lim}"
            ]

        if ("同事" in q) or ("colleague" in q_low):
            name = _extract_name(q)
            if name:
                name = _escape_single_quote(name)
                return [
                    "MATCH (p:Person {name: '%s'})-[:WORKS_AT]->(c:Company)<-[:WORKS_AT]-(other:Person) "
                    "WHERE other.name <> p.name RETURN p.name AS person, other.name AS colleague, c.name AS company "
                    "LIMIT %d"
                    % (name, lim)
                ]
            return [
                f"MATCH (p:Person)-[:WORKS_AT]->(c:Company)<-[:WORKS_AT]-(other:Person) WHERE other.name <> p.name "
                f"RETURN p.name AS person, other.name AS colleague, c.name AS company LIMIT {lim}"
            ]

        name = _extract_name(q)
        if name and (("哪家" in q or "哪个公司" in q or "where" in q_low) and ("工作" in q or "work" in q_low)):
            name = _escape_single_quote(name)
            return [
                "MATCH (p:Person {name: '%s'})-[:WORKS_AT]->(c:Company) RETURN p.name AS person, c.name AS company LIMIT %d"
                % (name, lim)
            ]

        if ("公司" in q and "员工" in q) or ("company" in q_low and "employee" in q_low):
            return [f"MATCH (c:Company)<-[:WORKS_AT]-(p:Person) RETURN c.name AS company, p.name AS person LIMIT {lim}"]

        return [f"MATCH (n)-[r]->(m) RETURN n.name AS from, type(r) AS relation, m.name AS to LIMIT {lim}"]


class CypherQuerier:
    def __init__(self, graph: GraphData):
        self._graph = graph

    def close(self):
        self._graph.close()

    def kg_serach(self, cyphers):
        count = len(cyphers)
        if count == 0:
            return []
        if count == 1:
            return self._graph.execute_query(cyphers[0])
        neo4j_res = []
        for cypher in cyphers:
            neo4j_res.extend(self._graph.execute_query(cypher))
        return neo4j_res


class Formatter:
    def __init__(self, llm=None):
        self._local_mode = LOCAL_KG_TEST_MODE
        self.llm = llm if llm is not None else _build_default_llm()

    def kg_results_format(self, kg_results):
        if self._local_mode or self.llm is None:
            return json.dumps(kg_results, ensure_ascii=False)
        prompt = TO_FORMAT_PROMPT.replace("{kg_results}", str(kg_results))
        try:
            return _invoke_text(self.llm, prompt)
        except Exception:
            return json.dumps(kg_results, ensure_ascii=False)


class AnswerGenerator:
    def __init__(self, llm=None, k=5):
        self._local_mode = LOCAL_KG_TEST_MODE
        self.llm = llm if llm is not None else _build_default_llm()
        self._memory = _SimpleMemory(k=k)

    def generate(self, query, kg_infomation, stream="no"):
        if self._local_mode or self.llm is None:
            text = self._generate_local_answer(query, kg_infomation)
            if stream == "no":
                return text
            if stream == "stream":
                return _split_chunks(text)
            if stream == "astream":
                async def _agen() -> AsyncIterator[_Chunk]:
                    for c in _split_chunks(text):
                        yield c
                return _agen()
            return text

        history = self._memory.to_history_text()
        prompt = (
            ANSWER_GENERATION_PROMPT_SYSTEM.replace("{history}", history)
            + "\n"
            + ANSWER_GENERATION_PROMPT_HUMAN.replace("{query}", query).replace("{kg_infomation}", str(kg_infomation))
        )
        if stream == "no":
            return _invoke_text(self.llm, prompt)
        if stream == "stream":
            try:
                return (_Chunk(getattr(c, "content", str(c))) for c in self.llm.stream(prompt))
            except Exception:
                text = self._generate_local_answer(query, kg_infomation)
                return _split_chunks(text)
        if stream == "astream":
            async def _agen_llm() -> AsyncIterator[_Chunk]:
                try:
                    async for c in self.llm.astream(prompt):
                        yield _Chunk(getattr(c, "content", str(c)))
                except Exception:
                    text = self._generate_local_answer(query, kg_infomation)
                    for ch in _split_chunks(text):
                        yield ch
            return _agen_llm()
        return _invoke_text(self.llm, prompt)

    def get_memory(self):
        return self._memory.as_dict()

    def save_memory(self, query, answer):
        self._memory.add(query, answer)

    def refresh_memory(self, k=5):
        self._memory = _SimpleMemory(k=k)

    def _generate_local_answer(self, query: str, kg_infomation: str) -> str:
        if not kg_infomation or kg_infomation in {"[]", "None", "null"}:
            return f"问题：{query}\n未在知识图谱中检索到结果。"

        parsed = None
        try:
            parsed = json.loads(kg_infomation)
        except Exception:
            parsed = None

        if isinstance(parsed, list) and parsed:
            lines = [f"问题：{query}", "知识图谱命中结果："]
            for idx, row in enumerate(parsed[:8], start=1):
                if isinstance(row, dict):
                    pairs = ", ".join(f"{k}={v}" for k, v in row.items())
                    lines.append(f"{idx}. {pairs}")
                else:
                    lines.append(f"{idx}. {row}")
            return "\n".join(lines)

        return f"问题：{query}\n知识图谱返回：{kg_infomation}"


class DefinedLLM:
    def __init__(self) -> None:
        pass

