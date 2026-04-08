from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from neo4j import GraphDatabase


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
CONTAINER_NAME = "kgb-neo4j-test"
NEO4J_HTTP_PORT = "17474"
NEO4J_BOLT_PORT = "17687"
NEO4J_URI = f"bolt://127.0.0.1:{NEO4J_BOLT_PORT}"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "password123"


def run(cmd: list[str], check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=ROOT,
        check=check,
        text=True,
        capture_output=capture,
    )


def upsert_env(key: str, value: str) -> None:
    if not ENV_FILE.exists():
        ENV_FILE.write_text("", encoding="utf-8")
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    out = []
    found = False
    for line in lines:
        if line.startswith(f"{key}="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")


def start_neo4j_container() -> None:
    run(["docker", "rm", "-f", CONTAINER_NAME], check=False)
    print("Starting Neo4j test container ...")
    run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER_NAME,
            "-p",
            f"{NEO4J_HTTP_PORT}:7474",
            "-p",
            f"{NEO4J_BOLT_PORT}:7687",
            "-e",
            f"NEO4J_AUTH={NEO4J_USER}/{NEO4J_PASSWORD}",
            "neo4j:5.23",
        ]
    )


def wait_for_neo4j(timeout_sec: int = 180) -> None:
    print("Waiting for Neo4j bolt endpoint ...")
    start = time.time()
    while time.time() - start < timeout_sec:
        try:
            driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
            with driver.session() as session:
                session.run("RETURN 1 AS ok").single()
            driver.close()
            print("Neo4j is ready.")
            return
        except Exception:
            time.sleep(2)
    raise TimeoutError("Neo4j did not become ready in time.")


def seed_graph() -> None:
    print("Seeding sample knowledge graph ...")
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n").consume()
        session.run(
            """
            CREATE
              (a:Person {name:'Alice'}),
              (b:Person {name:'Bob'}),
              (c:Person {name:'Charlie'}),
              (ac:Company {name:'Acme'}),
              (gx:Company {name:'Globex'}),
              (a)-[:WORKS_AT]->(ac),
              (b)-[:WORKS_AT]->(ac),
              (c)-[:WORKS_AT]->(gx)
            """
        ).consume()
    driver.close()


def create_sample_pdf() -> None:
    doc_dir = ROOT / "data"
    doc_dir.mkdir(parents=True, exist_ok=True)
    sample = doc_dir / "sample_contract.pdf"
    if not sample.exists():
        sample.write_bytes(
            b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]>>endobj\n"
            b"trailer<</Root 1 0 R>>\n%%EOF\n"
        )


def call_api_test_client() -> None:
    print("Running API checks (FastAPI TestClient) ...")
    code = r"""
from fastapi.testclient import TestClient
from src.api.server import app

c = TestClient(app)
print("health:", c.get('/health').json())
print("rag_stats:", c.get('/rag/stats').json())
print("rag_ingest:", c.post('/rag/ingest').json()['pdf_count'])
r = c.post('/unified/chat', json={'question':'Alice在哪家公司工作？'}).json()
print("unified_tool:", r['tools_used'][0]['name'])
print("unified_answer:", r['answer'][:220])
"""
    run([sys.executable, "-c", code], capture=False)


def call_streamlit_health() -> None:
    print("Starting Streamlit headless for health probe ...")
    p = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "web_ui.py",
            "--server.headless",
            "true",
            "--server.port",
            "8501",
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        ok = False
        for _ in range(45):
            time.sleep(2)
            try:
                with urllib.request.urlopen("http://127.0.0.1:8501/_stcore/health", timeout=2) as resp:
                    body = resp.read().decode("utf-8", errors="ignore")
                    if "ok" in body.lower():
                        ok = True
                        break
            except Exception:
                pass
        if not ok:
            raise RuntimeError("Streamlit did not pass health probe on port 8501.")
        print("streamlit_health: ok")
    finally:
        p.terminate()
        try:
            p.wait(timeout=8)
        except Exception:
            p.kill()


def main() -> None:
    print("=== Full KG Flow E2E Test ===")

    # Ensure env is aligned for local full-flow testing.
    upsert_env("NEO4J_URI", NEO4J_URI)
    upsert_env("NEO4J_USER", NEO4J_USER)
    upsert_env("NEO4J_PASSWORD", NEO4J_PASSWORD)
    upsert_env("LOCAL_KG_TEST_MODE", "true")

    os.environ["NEO4J_URI"] = NEO4J_URI
    os.environ["NEO4J_USER"] = NEO4J_USER
    os.environ["NEO4J_PASSWORD"] = NEO4J_PASSWORD
    os.environ["LOCAL_KG_TEST_MODE"] = "true"

    start_neo4j_container()
    wait_for_neo4j()
    seed_graph()
    create_sample_pdf()
    call_api_test_client()
    call_streamlit_health()

    print("=== PASS: Full KG + Docs + API + Streamlit flow is running ===")
    print(f"Neo4j Browser: http://127.0.0.1:{NEO4J_HTTP_PORT}")
    print("FastAPI docs: run `python -m src.api.server` then open http://127.0.0.1:8765/docs")
    print("Streamlit UI: run `streamlit run web_ui.py`")


if __name__ == "__main__":
    main()
