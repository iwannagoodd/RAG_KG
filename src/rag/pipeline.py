from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from langchain_openai.chat_models import ChatOpenAI

from src.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class RagResult:
    answer: str
    used_kg: bool
    source: str
    error: str = ""


class RagKgPipeline:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._kgb = None
        self._init_error = ""

    def _init_kgb(self) -> None:
        if self._kgb is not None or self._init_error:
            return
        try:
            from KGB_RAG import KGB_RAG  # lazy import; keep compatibility with existing project

            self._kgb = KGB_RAG()
        except Exception as exc:  # pragma: no cover - depends on local infra
            self._init_error = str(exc)
            logger.warning("KGB_RAG init failed, fallback to pure LLM: %s", exc)

    def _llm_fallback(self, question: str) -> str:
        if not self.settings.openai_api_key or not self.settings.openai_api_base:
            return (
                "知识图谱当前不可用，且未配置 OpenAI 兼容模型。"
                "请配置 `.env` 的 `NEO4J_*` 与 `OPENAI_API_*`。"
            )
        llm = ChatOpenAI(
            model=self.settings.default_model,
            api_key=self.settings.openai_api_key,
            base_url=self.settings.openai_api_base,
        )
        return llm.invoke(question).content

    def query(self, question: str) -> Dict[str, Any]:
        self._init_kgb()
        if self._kgb is None:
            answer = self._llm_fallback(question)
            return RagResult(
                answer=answer,
                used_kg=False,
                source="llm_fallback",
                error=self._init_error,
            ).__dict__

        try:
            answer = self._kgb.chat(question, stream="no")
            return RagResult(answer=answer, used_kg=True, source="neo4j_kg").__dict__
        except Exception as exc:  # pragma: no cover - runtime db/query/model failures
            return RagResult(
                answer=self._llm_fallback(question),
                used_kg=False,
                source="llm_fallback_after_kg_error",
                error=str(exc),
            ).__dict__

    def stats(self) -> Dict[str, Any]:
        doc_dir = Path(self.settings.document_dir)
        pdf_count = 0
        if doc_dir.exists():
            pdf_count = len(list(doc_dir.rglob("*.pdf")))
        return {
            "document_dir": str(doc_dir),
            "pdf_count": pdf_count,
            "neo4j_configured": bool(self.settings.neo4j_uri and self.settings.neo4j_user),
            "openai_configured": bool(self.settings.openai_api_base and self.settings.openai_api_key),
            "kgb_ready": bool(self._kgb is not None),
            "kgb_init_error": self._init_error,
        }

