"""patent-db 命令行工具

用法:
    patent-db stats                         # 数据库统计
    patent-db search "管道检测"              # 关键词搜索
    patent-db search "管道" --ipc F16L55    # IPC 前缀过滤
    patent-db search "储能" --fulltext      # 只搜有全文的
    patent-db ingest <zip路径>              # 增量入库 CNIPA 官方包
    patent-db get CN109388620B              # 按公开号查询
    patent-db export <out.json>             # 导出 JSON
"""

from __future__ import annotations

import argparse
import sys
import io
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)

from patent_db.storage.sqlite_store import PatentStore


def default_db() -> PatentStore:
    """默认数据库路径：环境变量 PATENT_DB 或 ./data/patents.db"""
    import os
    p = os.environ.get("PATENT_DB", "data/patents.db")
    return PatentStore(p)


def cmd_stats(args):
    store = default_db()
    s = store.stats()
    print("=" * 50)
    print(f"专利数据库统计")
    print("=" * 50)
    print(f"总量: {s[chr(116)+chr(111)+chr(116)+chr(97)+chr(108)]} 篇")
    print(f"有权利要求全文: {s[chr(119)+chr(105)+chr(116)+chr(104)+chr(95)+chr(99)+chr(108)+chr(97)+chr(105)+chr(109)+chr(115)]}")
    print(f"有说明书全文: {s[chr(119)+chr(105)+chr(116)+chr(104)+chr(95)+chr(100)+chr(101)+chr(115)+chr(99)+chr(114)+chr(105)+chr(112)+chr(116)+chr(105)+chr(111)+chr(110)]}")
    print(f"IPC 为空: {s[chr(101)+chr(109)+chr(112)+chr(116)+chr(121)+chr(95)+chr(105)+chr(112)+chr(99)]}")
    print(f"\n来源分布:")
    for src, cnt in s["by_source"].items():
        print(f"  {src}: {cnt}")
    store.close()


def cmd_search(args):
    store = default_db()
    rows = store.search(
        keyword=args.keyword,
        ipc_prefix=args.ipc,
        source=args.source,
        has_fulltext=args.fulltext,
        limit=args.limit,
    )
    print(f"命中 {len(rows)} 条:")
    for r in rows:
        tag = "[全文]" if r["has_claims"] else "[著录]"
        ipc = (r["ipc"] or "")[:40]
        print(f"  {tag} {r[chr(105)+chr(100)]} | {(r[chr(116)+chr(105)+chr(116)+chr(108)+chr(101)] or chr(63))[:35]} | {ipc}")
    store.close()


def cmd_get(args):
    store = default_db()
    p = store.get(args.pid)
    if not p:
        print(f"未找到: {args.pid}")
    else:
        print(f"公开号: {p[chr(105)+chr(100)]}")
        print(f"标题: {p[chr(116)+chr(105)+chr(116)+chr(108)+chr(101)]}")
        print(f"申请人: {p[chr(97)+chr(112)+chr(112)+chr(108)+chr(105)+chr(99)+chr(97)+chr(110)+chr(116)]}")
        print(f"申请日: {p[chr(97)+chr(112)+chr(112)+chr(108)+chr(105)+chr(99)+chr(97)+chr(116)+chr(105)+chr(111)+chr(110)+chr(95)+chr(100)+chr(97)+chr(116)+chr(101)]}")
        print(f"IPC: {p[chr(105)+chr(112)+chr(99)]}")
        print(f"来源: {p[chr(115)+chr(111)+chr(117)+chr(114)+chr(99)+chr(101)]}")
        print(f"摘要: {(p[chr(115)+chr(117)+chr(109)+chr(109)+chr(97)+chr(114)+chr(121)] or chr(63))[:200]}")
    store.close()


def cmd_ingest(args):
    from patent_db.pipeline.ingest import ingest_cnipa_package
    store = default_db()
    stats = ingest_cnipa_package(args.zip, store, args.extract_dir, args.limit)
    print("\n" + "=" * 50)
    print(f"入库完成:")
    print(f"  解析: {stats[chr(112)+chr(97)+chr(114)+chr(115)+chr(101)+chr(100)]} 条")
    print(f"  新增: {stats[chr(105)+chr(110)+chr(115)+chr(101)+chr(114)+chr(116)+chr(101)+chr(100)]}")
    print(f"  更新: {stats[chr(117)+chr(112)+chr(100)+chr(97)+chr(116)+chr(101)+chr(100)]}")
    print(f"  解析失败: {stats[chr(101)+chr(114)+chr(114)+chr(111)+chr(114)+chr(115)]}")
    print(f"  库总量: {stats[chr(116)+chr(111)+chr(116)+chr(97)+chr(108)]}")
    store.close()


def cmd_export(args):
    store = default_db()
    n = store.export_json(args.out)
    print(f"已导出 {n} 篇 → {args.out}")
    store.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="patent-db", description="中国专利数据库工具")
    sub = parser.add_subparsers(dest="cmd")

    p_stats = sub.add_parser("stats", help="数据库统计")
    p_stats.set_defaults(fn=cmd_stats)

    p_search = sub.add_parser("search", help="搜索专利")
    p_search.add_argument("keyword", nargs="?", default="", help="关键词")
    p_search.add_argument("--ipc", default="", help="IPC 前缀过滤")
    p_search.add_argument("--source", default="", help="来源过滤")
    p_search.add_argument("--fulltext", action="store_true", help="只搜有全文的")
    p_search.add_argument("--limit", type=int, default=20, help="返回条数")
    p_search.set_defaults(fn=cmd_search)

    p_get = sub.add_parser("get", help="按公开号查询")
    p_get.add_argument("pid", help="公开号如 CN109388620B")
    p_get.set_defaults(fn=cmd_get)

    p_ingest = sub.add_parser("ingest", help="增量入库 CNIPA 官方包")
    p_ingest.add_argument("zip", help="外层 zip 路径")
    p_ingest.add_argument("--extract-dir", default="output/cnipa_extract", help="解压目录")
    p_ingest.add_argument("--limit", type=int, default=0, help="最多处理条数")
    p_ingest.set_defaults(fn=cmd_ingest)

    p_export = sub.add_parser("export", help="导出 JSON")
    p_export.add_argument("out", help="输出文件路径")
    p_export.set_defaults(fn=cmd_export)

    args = parser.parse_args(argv)
    if not hasattr(args, "fn"):
        parser.print_help()
        return 1
    args.fn(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
