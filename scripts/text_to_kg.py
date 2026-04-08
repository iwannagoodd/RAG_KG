from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from graph_database import GraphData
from config import neo4j_config


@dataclass
class Triple:
    subject: str
    relation: str
    obj: str
    subject_label: str = "Entity"
    object_label: str = "Entity"


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"[。！？!?;\n]+", text)
    return [p.strip() for p in parts if p.strip()]


def extract_triples(sentence: str) -> List[Triple]:
    triples: List[Triple] = []

    # Alice在Acme工作 / Alice works at Acme
    m = re.search(r"^([\w\u4e00-\u9fa5\-]+)\s*(?:在|于)\s*([\w\u4e00-\u9fa5\-]+)\s*(?:工作|任职)$", sentence)
    if m:
        triples.append(
            Triple(
                subject=m.group(1),
                relation="WORKS_AT",
                obj=m.group(2),
                subject_label="Person",
                object_label="Company",
            )
        )
        return triples

    m = re.search(
        r"^([A-Za-z][A-Za-z0-9_\-]*)\s+(?:works at|work at|is employed by)\s+([A-Za-z][A-Za-z0-9_\-]*)$",
        sentence,
        flags=re.IGNORECASE,
    )
    if m:
        triples.append(
            Triple(
                subject=m.group(1),
                relation="WORKS_AT",
                obj=m.group(2),
                subject_label="Person",
                object_label="Company",
            )
        )
        return triples

    # 张三认识李四 / Alice knows Bob
    m = re.search(r"^([\w\u4e00-\u9fa5\-]+)\s*(?:认识|了解)\s*([\w\u4e00-\u9fa5\-]+)$", sentence)
    if m:
        triples.append(Triple(subject=m.group(1), relation="KNOWS", obj=m.group(2), subject_label="Person", object_label="Person"))
        return triples

    m = re.search(
        r"^([A-Za-z][A-Za-z0-9_\-]*)\s+knows\s+([A-Za-z][A-Za-z0-9_\-]*)$",
        sentence,
        flags=re.IGNORECASE,
    )
    if m:
        triples.append(Triple(subject=m.group(1), relation="KNOWS", obj=m.group(2), subject_label="Person", object_label="Person"))
        return triples

    # 通用格式: A|REL|B
    if "|" in sentence:
        parts = [p.strip() for p in sentence.split("|")]
        if len(parts) == 3 and parts[0] and parts[1] and parts[2]:
            rel = re.sub(r"[^A-Za-z0-9_]", "_", parts[1].upper())
            triples.append(Triple(subject=parts[0], relation=rel, obj=parts[2]))
            return triples

    return triples


def upsert_triple(graph: GraphData, t: Triple) -> None:
    query = f"""
    MERGE (s:{t.subject_label} {{name: $subject}})
    MERGE (o:{t.object_label} {{name: $obj}})
    MERGE (s)-[r:{t.relation}]->(o)
    SET r.source = 'text_import', r.updated_at = timestamp()
    RETURN s.name AS subject, type(r) AS relation, o.name AS object
    """
    graph.execute_write(query, {"subject": t.subject, "obj": t.obj})


def load_text(args: argparse.Namespace) -> str:
    if args.text:
        return args.text.strip()
    if args.file:
        return Path(args.file).read_text(encoding="utf-8")
    return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Import plain text into Neo4j knowledge graph.")
    parser.add_argument("--text", type=str, default="", help="Input text, e.g. 'Alice在Acme工作。Bob认识Alice'")
    parser.add_argument("--file", type=str, default="", help="UTF-8 text file path")
    args = parser.parse_args()

    text = load_text(args)
    if not text:
        print("No input text. Use --text or --file.")
        return

    graph = GraphData(uri=neo4j_config.url, user=neo4j_config.username, password=neo4j_config.password)
    imported = 0
    skipped = []
    try:
        for s in split_sentences(text):
            triples = extract_triples(s)
            if not triples:
                skipped.append(s)
                continue
            for t in triples:
                upsert_triple(graph, t)
                imported += 1
    finally:
        graph.close()

    print(f"Imported triples: {imported}")
    if skipped:
        print("Skipped sentences (unrecognized):")
        for s in skipped:
            print(f"- {s}")


if __name__ == "__main__":
    main()

