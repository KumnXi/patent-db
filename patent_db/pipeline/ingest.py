"""增量入库管道

用法:
    from patent_db.pipeline.ingest import ingest_cnipa_package

流程:
    1. 解压外层 zip（.NET）
    2. 逐内层 zip 解析详情 XML
    3. 批量 UPSERT 到 SQLite（自动跳过已存在）
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Any

from patent_db.sources.cnipa_official import (
    extract_outer_zip,
    iter_inner_xmls,
    parse_detail_xml,
)
from patent_db.storage.sqlite_store import PatentStore


def ingest_cnipa_package(zip_path, store, extract_dir="output/cnipa_extract", limit=0):
    """入库一个 CNIPA 官方数据包

    Args:
        zip_path: 外层 zip 路径
        store: SQLite 存储
        extract_dir: 解压目录
        limit: 最多处理条数（0=全部）

    Returns:
        {parsed, inserted, updated, errors, total}
    """
    zip_path = Path(zip_path)
    extract_dir = Path(extract_dir)

    print(f"[1/3] 解压外层包: {zip_path.name}")
    extract_outer_zip(zip_path, extract_dir)

    print("[2/3] 解析详情 XML ...")
    batch = []
    stats = {"parsed": 0, "inserted": 0, "updated": 0, "errors": 0}
    total_in_db = store.count()

    for zip_name, xml_name, xml_text in iter_inner_xmls(extract_dir):
        try:
            entry = parse_detail_xml(xml_text)
        except Exception:
            stats["errors"] += 1
            continue
        if entry is None:
            stats["errors"] += 1
            continue
        stats["parsed"] += 1
        batch.append(entry)
        if len(batch) >= 500:
            r = store.upsert_many(batch)
            stats["inserted"] += r["inserted"]
            stats["updated"] += r["updated"]
            batch = []
        if limit and stats["parsed"] >= limit:
            break

    if batch:
        r = store.upsert_many(batch)
        stats["inserted"] += r["inserted"]
        stats["updated"] += r["updated"]

    stats["total"] = store.count()
    stats["new_total"] = stats["total"] - total_in_db
    return stats
