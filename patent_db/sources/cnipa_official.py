"""CNIPA 官方标准化著录数据源

数据包结构（用户从 CNIPA 数据服务获取的周更包）:
    外层 zip（20260728.zip）
    ├── INDEX-CN-20260728-B-001.XML   主索引（8860 条著录清单）
    └── 20260728-N-001.ZIP           内层数据包（每条含详情 XML + JPG）
        └── CN.../CN....XML          详情著录（标题/摘要/IPC/申请人）

注意: 外层 zip 的 Python zipfile 兼容性差（Bad magic number），
      需先用 .NET PowerShell 解压（脚本自动处理）。

用法:
    from patent_db.sources.cnipa_official import parse_detail_xml, extract_outer_zip
"""

from __future__ import annotations

import re
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, List


def _extract_first(xml_text: str, tag: str) -> str:
    """正则提取第一个指定标签的文本（支持命名空间）"""
    m = re.search(
        r"<[a-zA-Z0-9_]+:" + tag + r"[^>]*>(.*?)</[a-zA-Z0-9_]+:" + tag + r">",
        xml_text, re.S)
    return m.group(1).strip() if m else ""


def _extract_all(xml_text: str, tag: str) -> list:
    """正则提取所有指定标签的文本"""
    out = []
    for m in re.finditer(
            r"<[a-zA-Z0-9_]+:" + tag + r"[^>]*>(.*?)</[a-zA-Z0-9_]+:" + tag + r">",
            xml_text, re.S):
        t = m.group(1).strip()
        if t:
            out.append(t)
    return out


def parse_detail_xml(xml_text: str) -> Optional[Dict]:
    """解析单条详情 XML → 著录信息 dict

    实测: 8862 条 0 失败，含标题/摘要/IPC 全量/申请人/日期
    """
    pub_num = _extract_first(xml_text, "DocNumber")
    if not pub_num or not pub_num.isdigit():
        return None
    pub_num = str(int(pub_num))
    kind = _extract_first(xml_text, "Kind") or "B"
    pid = f"CN{pub_num}{kind}"

    titles = _extract_all(xml_text, "InventionTitle")
    title = titles[0] if titles else ""

    abs_parts = _extract_all(xml_text, "Paragraphs")
    summary = "".join(abs_parts).strip()

    # IPC: <base:Text>G06F   16/176   (2019.01)</base:Text>
    ipc_codes = []
    for m in re.finditer(r"<[a-zA-Z0-9_]+:Text>([^<]+)</[a-zA-Z0-9_]+:Text>", xml_text):
        t = m.group(1).strip()
        if re.match(r"^[A-H]\d{2}[A-Z]", t):
            parts = t.split()
            if parts:
                code = parts[0].strip()
                if len(parts) > 1 and re.match(r"^\d+/\d+$", parts[1]):
                    code = parts[0] + parts[1]
                code = code.replace(" ", "")
                if code not in ipc_codes:
                    ipc_codes.append(code)
    ipc = "; ".join(ipc_codes)

    applicants = []
    for m in re.finditer(
            r"<[a-zA-Z0-9_]+:Applicant[^>]*>.*?<[a-zA-Z0-9_]+:Name>(.*?)</[a-zA-Z0-9_]+:Name>",
            xml_text, re.S):
        t = m.group(1).strip()
        if t and t not in applicants:
            applicants.append(t)
    applicant = "; ".join(applicants)

    inventors = []
    for m in re.finditer(
            r"<[a-zA-Z0-9_]+:Inventor[^>]*>.*?<[a-zA-Z0-9_]+:Name>(.*?)</[a-zA-Z0-9_]+:Name>",
            xml_text, re.S):
        t = m.group(1).strip()
        if t and t not in inventors:
            inventors.append(t)
    inventor = "; ".join(inventors)

    app_nums = _extract_all(xml_text, "DocNumber")
    app_num = app_nums[2] if len(app_nums) > 2 else (app_nums[1] if len(app_nums) > 1 else "")
    dates = _extract_all(xml_text, "Date")
    pub_date = dates[0] if dates else ""
    app_date = dates[1] if len(dates) > 1 else ""
    m_app = re.search(
        r"<[a-zA-Z0-9_]+:ApplicationReference[^>]*>.*?<[a-zA-Z0-9_]+:Date>(\d{8})</[a-zA-Z0-9_]+:Date>",
        xml_text, re.S)
    if m_app:
        app_date = m_app.group(1)
    m_pub = re.search(
        r"<[a-zA-Z0-9_]+:PublicationReference[^>]*>.*?<[a-zA-Z0-9_]+:Date>(\d{8})</[a-zA-Z0-9_]+:Date>",
        xml_text, re.S)
    if m_pub:
        pub_date = m_pub.group(1)

    return {
        "id": pid,
        "title": title,
        "applicant": applicant,
        "application_number": app_num,
        "application_date": app_date,
        "public_date": pub_date,
        "ipc": ipc,
        "summary": summary,
        "inventor": inventor,
        "source": "cnipa_official",
        "updated_at": datetime.now().isoformat(),
    }


def extract_outer_zip(zip_path: Path, extract_dir: Path) -> bool:
    """用 .NET 解压外层 zip（Python zipfile 兼容性差）"""
    marker = extract_dir / f"{zip_path.stem}.done"
    if marker.exists():
        return True
    extract_dir.mkdir(parents=True, exist_ok=True)
    ps = (
        "Add-Type -AssemblyName System.IO.Compression.FileSystem; "
        f'$zpath = "{zip_path}"; '
        f'$outdir = "{extract_dir}"; '
        "New-Item -ItemType Directory -Force -Path $outdir | Out-Null; "
        "$zip = [System.IO.Compression.ZipFile]::OpenRead($zpath); "
        "foreach ($e in $zip.Entries) { "
        '  $safe = $e.FullName.TrimStart("/") -replace "/", "\\"; '
        "  $target = Join-Path $outdir $safe; "
        "  $dir = Split-Path $target -Parent; "
        '  if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }; '
        '  if ($e.Length -eq 0) { continue }; '
        "  [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $target, $true); "
        "}; "
        "$zip.Dispose()"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"解压失败: {r.stderr[-300:]}")
    marker.write_text("ok")
    return True


def iter_inner_xmls(extract_dir: Path):
    """遍历解压后的所有内层 zip，产出 (zip_name, xml_name, xml_text)"""
    inner_zips = sorted(extract_dir.rglob("*.ZIP")) or sorted(extract_dir.rglob("*.zip"))
    for iz in inner_zips:
        try:
            z = zipfile.ZipFile(str(iz))
        except zipfile.BadZipFile:
            continue
        for name in z.namelist():
            if name.endswith(".XML"):
                try:
                    xml_text = z.read(name).decode("utf-8", errors="replace")
                    yield iz.name, name, xml_text
                except Exception:
                    continue
        z.close()
