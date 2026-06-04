from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any
import pandas as pd
from docx import Document
from .utils import extract_percent, extract_stock_code, normalize_name


def _iter_docx_text(path: str) -> list[str]:
    doc = Document(path)
    lines: list[str] = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            lines.append(t)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return lines


def parse_top30_docx(uploaded_file, stock_master: pd.DataFrame | None = None) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix if hasattr(uploaded_file, "name") else ".docx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getbuffer())
        path = tmp.name

    rows: list[dict[str, Any]] = []
    lines = _iter_docx_text(path)
    for rank, line in enumerate(lines, start=1):
        code = extract_stock_code(line)
        pct = extract_percent(line)
        clean = re.sub(r"^\s*\d+[\).\-\s]+", "", line)
        clean = re.sub(r"\d{6}", "", clean)
        clean = re.sub(r"[+\-]?\d+(?:\.\d+)?\s*%", "", clean)
        clean = clean.replace("|", " ")
        tokens = [t for t in re.split(r"\s+", clean.strip()) if t]
        name = tokens[0] if tokens else ""
        if not name and code and stock_master is not None and not stock_master.empty:
            m = stock_master[stock_master["code"] == code]
            if not m.empty:
                name = str(m.iloc[0]["name"])
        if name:
            rows.append({"rank": rank, "code": code, "name": name, "change_pct": pct, "raw": line})

    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["rank", "code", "name", "change_pct", "raw"])

    if stock_master is not None and not stock_master.empty:
        df = enrich_with_stock_master(df, stock_master)
    return df.drop_duplicates(subset=["code", "name"], keep="first").reset_index(drop=True)


def enrich_with_stock_master(df: pd.DataFrame, stock_master: pd.DataFrame) -> pd.DataFrame:
    sm = stock_master.copy()
    sm["norm"] = sm["name"].map(normalize_name)
    code_to_name = dict(zip(sm["code"], sm["name"]))
    norm_to_row = {r["norm"]: r for _, r in sm.iterrows()}

    codes, markets = [], []
    for _, row in df.iterrows():
        code = row.get("code")
        name = row.get("name", "")
        if code and code in code_to_name:
            matched = sm[sm["code"] == code].iloc[0]
            codes.append(code)
            markets.append(matched.get("market", ""))
            continue
        n = normalize_name(name)
        matched = norm_to_row.get(n)
        if matched is not None:
            codes.append(matched.get("code"))
            markets.append(matched.get("market", ""))
        else:
            codes.append(code)
            markets.append("")
    df = df.copy()
    df["code"] = codes
    df["market"] = markets
    return df
