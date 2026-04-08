from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan PDF documents for local lightweight ingestion.")
    parser.add_argument("--reset", action="store_true", help="Reserved flag for compatibility")
    args = parser.parse_args()

    settings = get_settings()
    doc_dir = Path(settings.document_dir)
    doc_dir.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(doc_dir.rglob("*.pdf"))

    print(f"document_dir={doc_dir}")
    print(f"reset={args.reset}")
    print(f"pdf_count={len(pdfs)}")
    for p in pdfs:
        print(p)

    print("当前版本为轻量本地模式：已完成文档扫描，未执行向量入库。")


if __name__ == "__main__":
    main()
