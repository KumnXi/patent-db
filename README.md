# patent-db — 中国专利数据库

面向独立开发者的中国专利数据管道：**CNIPA 官方周更包 → SQLite 主存储 → 向量检索**。

## 特性

- **免费数据源**：CNIPA 官方标准化著录数据（每周更新批次），免代理、免 API 费用
- **增量入库**：SQLite UPSERT，实测 5000 条增量 0.03s（vs JSON 全量重写 3.97s）
- **快速查询**：IPC 前缀/关键词/日期范围组合检索，实测 <50ms
- **轻量**：无重型依赖（SQLite 内置 + scikit-learn），单机可跑
- **可扩展**：数据源适配器模式，可接入 Google Patents / Firecrawl / USPTO PatentsView

## 快速开始

```bash
pip install -e .
patent-db stats
patent-db search "管道检测" --ipc F16L55
patent-db ingest data/cnipa_raw/20260728.zip
```

## 数据源矩阵

| 数据源 | 免费 | 免代理 | 覆盖 | 用途 |
|---|---|---|---|---|
| CNIPA 官方周更包 | ✅ | ✅ | 中国全部 | 主源（著录+摘要） |
| Google Patents | ✅ | ❌ | 全球 | 全文补充 |
| Firecrawl 云端 | 部分 | ✅ | Google Patents 页 | 精选全文 |
| USPTO PatentsView | ✅ | ⚠️ | 美国 800 万+ | 英文补充 |

## 架构

```
sources/     数据源适配器（CNIPA/Google/Firecrawl/PatentsView）
storage/     SQLite 主存储 + RAG 向量索引
pipeline/    ETL 管道（增量入库/去重/标注）
api/         查询接口（search/stats，可扩展 FastAPI）
scripts/     一键更新/迁移/重建
```

## CLI

```bash
patent-db stats                    # 数据库统计
patent-db search "关键词" --ipc 前缀
patent-db search "储能" --fulltext # 只搜有全文
patent-db get CN109388620B        # 按公开号查询
patent-db ingest <官方zip>         # 增量入库
patent-db export out.json         # 导出 JSON
```

## 数据目录

```
data/
  patents.db          # SQLite 主存储（gitignore）
  cnipa_raw/          # 官方周更包原始 zip（gitignore，手动获取）
  rag_index/          # 向量索引（可重建）
```

## License

MIT