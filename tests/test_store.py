"""SQLite 存储层测试"""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from patent_db.storage.sqlite_store import PatentStore


def make_store(tmp):
    return PatentStore(str(tmp / "test.db"))


def test_upsert_and_count(tmp_path):
    store = make_store(tmp_path)
    r = store.upsert_many([
        {"id": "CN100000001A", "title": "测试专利1", "ipc": "H02J3/00", "source": "test"},
        {"id": "CN100000002B", "title": "测试专利2", "ipc": "F16L55/26", "source": "test"},
    ])
    assert r["inserted"] == 2
    assert store.count() == 2
    store.close()


def test_upsert_update(tmp_path):
    store = make_store(tmp_path)
    store.upsert({"id": "CN1", "title": "旧标题"})
    store.upsert({"id": "CN1", "title": "新标题"})
    assert store.count() == 1
    assert store.get("CN1")["title"] == "新标题"
    store.close()


def test_search_by_ipc(tmp_path):
    store = make_store(tmp_path)
    store.upsert_many([
        {"id": "CN1", "title": "配电", "ipc": "H02J3/38"},
        {"id": "CN2", "title": "管道机器人", "ipc": "F16L55/26"},
        {"id": "CN3", "title": "管道检测", "ipc": "F16L55/28"},
    ])
    rows = store.search(ipc_prefix="F16L")
    assert len(rows) == 2
    rows = store.search(keyword="管道")
    assert len(rows) == 2
    store.close()


def test_search_fulltext_only(tmp_path):
    store = make_store(tmp_path)
    store.upsert_many([
        {"id": "CN1", "title": "有全文", "claims": "权利要求...", "has_claims": True},
        {"id": "CN2", "title": "仅著录", "has_claims": False},
    ])
    rows = store.search(has_fulltext=True)
    assert len(rows) == 1
    assert rows[0]["id"] == "CN1"
    store.close()


def test_stats(tmp_path):
    store = make_store(tmp_path)
    store.upsert_many([
        {"id": "CN1", "ipc": "H02J3/00", "source": "a"},
        {"id": "CN2", "ipc": "H02J3/38", "source": "b"},
        {"id": "CN3", "ipc": "", "source": "b"},
    ])
    s = store.stats()
    assert s["total"] == 3
    assert s["empty_ipc"] == 1
    assert s["by_source"] == {"a": 1, "b": 2}
    store.close()
