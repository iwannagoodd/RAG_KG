from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

from src.agent.core import Text2SQLAgent
from src.agent.unified_core import UnifiedAgent
from src.config import get_settings
from src.logging_config import configure_logging, get_logger
from src.mcp_server.tools import RAGTools, SQLExecutorTools

settings = get_settings()
configure_logging(settings.log_level, settings.log_file, settings.log_rich_output)
logger = get_logger(__name__)

app = FastAPI(title="KGB-RAG Unified Service", version="0.2.0")

sql_tools = SQLExecutorTools()
rag_tools = RAGTools()
text2sql_agent = Text2SQLAgent(sql_tools)
unified_agent = UnifiedAgent()


class ChatRequest(BaseModel):
    question: str = Field(..., description="用户问题")
    history: Optional[List[Dict[str, str]]] = Field(default=None)


class SQLChatRequest(BaseModel):
    question: str
    auto_fix: bool = True


class SwitchDatabaseRequest(BaseModel):
    database: str


class SQLExecuteRequest(BaseModel):
    sql: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/unified/chat")
def unified_chat(req: ChatRequest):
    logger.info("Unified chat question: %s", req.question)
    return unified_agent.chat(req.question, req.history)


@app.post("/chat")
def text2sql_chat(req: SQLChatRequest):
    logger.info("Text2SQL question: %s", req.question)
    return text2sql_agent.chat(req.question, auto_fix=req.auto_fix)


@app.get("/databases")
def list_databases():
    return sql_tools.list_databases()


@app.post("/database/switch")
def switch_database(req: SwitchDatabaseRequest):
    return sql_tools.switch_database(req.database)


@app.get("/schema")
def get_schema():
    return sql_tools.get_schema()


@app.post("/sql/execute")
def execute_sql(req: SQLExecuteRequest):
    return sql_tools.execute_sql(req.sql)


@app.post("/rag/ingest")
def ingest_documents(reset: bool = False):
    doc_dir = Path(settings.document_dir)
    doc_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(str(p) for p in doc_dir.rglob("*.pdf"))
    return {
        "success": True,
        "message": "当前版本为本地轻量模式：仅扫描文档目录，未接入 Milvus 入库。",
        "reset": reset,
        "pdf_count": len(files),
        "files": files,
    }


@app.get("/rag/stats")
def rag_stats():
    return rag_tools.rag_stats()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.api.server:app", host=settings.api_host, port=settings.api_port, reload=False)

