"""从撰写助手数据库迁移到 patent-db SQLite

用法:
    python scripts/migrate_from_assistant.py \
        --source "D:/Jupyter code/专利撰写助手/data/patent_database/index.json.gz" \
        --db data/patents.db
"""

import sys
import io
import json
import gzip
import argparse
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from patent_db.storage.sqlite_store import PatentStore


def main():
    parser = argparse.ArgumentParser(description="迁移到 SQLite")
    parser.add_argument("--source", required=True, help="index.json 或 .json.gz 路径")
    parser.add_argument("--db", default="data/patents.db", help="SQLite 输出路径")
    args = parser.parse_args()

    src = Path(args.source)
    print(f"读取: {src}")
    if src.suffix == ".gz":
        with gzip.open(src, "rt", encoding="utf-8") as f:
            db = json.load(f)
    else:
        db = json.loads(src.read_text(encoding="utf-8"))

    patents = db.get("patents", {})
    print(f"专利数: {len(patents)}")

    store = PatentStore(args.db)
    # 转成 store 字段格式
    rows = []
    for pid, p in patents.items():
        rows.append({
            "id": pid,
            "title": p.get("title", ""),
            "applicant": p.get("applicant", ""),
            "application_number": p.get("application_number", ""),
            "application_date": p.get("application_date", ""),
            "public_date": p.get("public_date", ""),
            "ipc": p.get("ipc", ""),
            "summary": p.get("summary", ""),
            "claims": p.get("claims", ""),
            "description": p.get("description", ""),
            "inventor": p.get("inventor", ""),
            "legal_status": p.get("legal_status", ""),
            "source": p.get("source", ""),
            "has_claims": p.get("has_claims", False),
            "has_description": p.get("has_description", False),
            "updated_at": p.get("crawled_at", ""),
        })

    r = store.upsert_many(rows)
    print(f"\n迁移完成:")
    print(f"  新增: {r[chr(105)+chr(110)+chr(115)+chr(101)+chr(114)+chr(116)+chr(101)+chr(100)]}")
    print(f"  更新: {r[chr(117)+chr(112)+chr(100)+chr(97)+chr(116)+chr(101)+chr(100)]}")
    print(f"  库总量: {store.count()}")
    store.close()


if __name__ == "__main__":
    main()
