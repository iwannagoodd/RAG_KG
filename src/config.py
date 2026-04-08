from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv(override=True)


def _to_bool(value: str, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _to_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    openai_api_base: str
    openai_api_key: str
    default_model: str

    database_dir: str
    default_database: str

    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str

    milvus_host: str
    milvus_port: int
    milvus_collection_prefix: str

    embedding_provider: str
    embedding_api_base: str
    embedding_api_key: str
    embedding_model: str
    embedding_dim: int

    rag_top_k: int
    rag_rerank_top_k: int
    document_dir: str

    log_level: str
    log_file: str
    log_rich_output: bool

    sql_allow_write: bool
    sql_max_rows: int
    sql_timeout_seconds: int

    enable_query_rewrite: bool
    function_call_max_steps: int
    local_kg_test_mode: bool

    api_host: str
    api_port: int


def get_settings() -> Settings:
    return Settings(
        openai_api_base=os.getenv("OPENAI_API_BASE", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        default_model=os.getenv("DEFAULT_MODEL", "gpt-4o").strip(),
        database_dir=os.getenv("DATABASE_DIR", "./test_database").strip(),
        default_database=os.getenv("DEFAULT_DATABASE", "default").strip(),
        neo4j_uri=os.getenv("NEO4J_URI", "").strip(),
        neo4j_user=os.getenv("NEO4J_USER", "").strip(),
        neo4j_password=os.getenv("NEO4J_PASSWORD", "").strip(),
        milvus_host=os.getenv("MILVUS_HOST", "localhost").strip(),
        milvus_port=_to_int(os.getenv("MILVUS_PORT"), 19530),
        milvus_collection_prefix=os.getenv("MILVUS_COLLECTION_PREFIX", "kgb").strip(),
        embedding_provider=os.getenv("EMBEDDING_PROVIDER", "dashscope").strip(),
        embedding_api_base=os.getenv("EMBEDDING_API_BASE", "").strip(),
        embedding_api_key=os.getenv("EMBEDDING_API_KEY", "").strip(),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-v4").strip(),
        embedding_dim=_to_int(os.getenv("EMBEDDING_DIM"), 1024),
        rag_top_k=_to_int(os.getenv("RAG_TOP_K"), 10),
        rag_rerank_top_k=_to_int(os.getenv("RAG_RERANK_TOP_K"), 5),
        document_dir=os.getenv("DOCUMENT_DIR", "./data").strip(),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        log_file=os.getenv("LOG_FILE", "").strip(),
        log_rich_output=_to_bool(os.getenv("LOG_RICH_OUTPUT"), True),
        sql_allow_write=_to_bool(os.getenv("SQL_ALLOW_WRITE"), False),
        sql_max_rows=_to_int(os.getenv("SQL_MAX_ROWS"), 1000),
        sql_timeout_seconds=_to_int(os.getenv("SQL_TIMEOUT_SECONDS"), 30),
        enable_query_rewrite=_to_bool(os.getenv("ENABLE_QUERY_REWRITE"), True),
        function_call_max_steps=_to_int(os.getenv("FUNCTION_CALL_MAX_STEPS"), 5),
        local_kg_test_mode=_to_bool(os.getenv("LOCAL_KG_TEST_MODE"), False),
        api_host=os.getenv("API_HOST", "0.0.0.0").strip(),
        api_port=_to_int(os.getenv("API_PORT"), 8765),
    )
