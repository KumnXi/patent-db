"""一键增量更新（可挂 Windows 任务计划）

用法:
    python scripts/one_click_update.py                          # 扫描 data/cnipa_raw 新包入库
    python scripts/one_click_update.py --zip data/cnipa_raw/xxx.zip  # 指定包
    python scripts/one_click_update.py --rebuild-rag           # 入库后重建向量索引

Windows 任务计划（每周一次）:
    schtasks /create /tn "patent-db-update" /tr "D:/Anaconda3/envs/mathmodel/python.exe D:/Jupyter code/patent-db/scripts/one_click_update.py" /sc weekly /d SUN /st 02:00
"""

import sys
import io
import argparse
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from patent_db.storage.sqlite_store import PatentStore
from patent_db.pipeline.ingest import ingest_cnipa_package


def find_new_packages(raw_dir: Path) -> list:
    """扫描未入库的官方数据包（按 .done 标记判断）"""
    new = []
    for z in sorted(raw_dir.rglob("*.zip")):
        marker = Path("output/cnipa_extract") / f"{z.stem}.done"
        if not marker.exists():
            new.append(z)
    return new


def main():
    parser = argparse.ArgumentParser(description="一键周更")
    parser.add_argument("--zip", default="", help="指定数据包路径")
    parser.add_argument("--raw-dir", default="data/cnipa_raw", help="扫描目录")
    parser.add_argument("--db", default="data/patents.db", help="数据库路径")
    parser.add_argument("--rebuild-rag", action="store_true", help="入库后重建向量索引")
    args = parser.parse_args()

    store = PatentStore(args.db)
    before = store.count()
    print(f"更新前: {before} 篇")

    # 确定数据包
    if args.zip:
        packages = [Path(args.zip)]
    else:
        packages = find_new_packages(Path(args.raw_dir))

    if not packages:
        print("没有新的数据包")
        store.close()
        return

    for z in packages:
        print(f"\n处理: {z}")
        stats = ingest_cnipa_package(z, store)
        print(f"  新增 {stats[chr(105)+chr(110)+chr(115)+chr(101)+chr(114)+chr(116)+chr(101)+chr(100)]} | 更新 {stats[chr(117)+chr(112)+chr(100)+chr(97)+chr(116)+chr(101)+chr(100)]} | 失败 {stats[chr(101)+chr(114)+chr(114)+chr(111)+chr(114)+chr(115)]}")

    after = store.count()
    print(f"\n更新后: {after} 篇 (+{after - before})")
    store.close()

    if args.rebuild_rag:
        print("\n重建向量索引 ...")
        from patent_db.storage.rag_index import build_rag_index
        build_rag_index(args.db)


if __name__ == "__main__":
    main()
