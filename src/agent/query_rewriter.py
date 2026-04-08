from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Dict, List


def _daterange(start: date, end: date) -> Dict[str, str]:
    return {"start": f"'{start.isoformat()}'", "end": f"'{end.isoformat()}'"}


def parse_time_expressions(text: str, today: date | None = None) -> List[Dict[str, object]]:
    today = today or date.today()
    found: List[Dict[str, object]] = []

    static_map = {
        "今天": _daterange(today, today),
        "昨天": _daterange(today - timedelta(days=1), today - timedelta(days=1)),
        "前天": _daterange(today - timedelta(days=2), today - timedelta(days=2)),
        "今年": _daterange(date(today.year, 1, 1), date(today.year, 12, 31)),
        "去年": _daterange(date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)),
    }
    for k, v in static_map.items():
        if k in text:
            found.append({"original": k, "sql_value": v})

    m_days = re.search(r"最近\s*(\d+)\s*天", text)
    if m_days:
        days = int(m_days.group(1))
        end = today
        start = today - timedelta(days=max(days - 1, 0))
        found.append({"original": m_days.group(0), "sql_value": _daterange(start, end)})

    m_quarter = re.search(r"(\d{4})年?第([1-4])季度|(\d{4})\s*Q([1-4])", text, flags=re.IGNORECASE)
    if m_quarter:
        year = int(m_quarter.group(1) or m_quarter.group(3))
        q = int(m_quarter.group(2) or m_quarter.group(4))
        start_month = (q - 1) * 3 + 1
        start = date(year, start_month, 1)
        if q == 4:
            end = date(year, 12, 31)
        else:
            end = date(year, start_month + 3, 1) - timedelta(days=1)
        found.append({"original": m_quarter.group(0), "sql_value": _daterange(start, end)})

    return found


def rewrite_query(query: str, history: List[Dict[str, str]] | None = None, enable: bool = True) -> str:
    if not enable:
        return query

    text = query.strip()
    if not text:
        return text

    # Resolve simple pronouns with last user topic.
    if history:
        last_user = ""
        for msg in reversed(history):
            if msg.get("role") == "user":
                last_user = msg.get("content", "")
                break
        if last_user and any(p in text for p in ("它", "这个", "这些", "该")):
            text = f"{last_user}。补充问题：{text}"

    times = parse_time_expressions(text)
    if times:
        hints = "; ".join(
            f"{item['original']} -> {item['sql_value']['start']} 到 {item['sql_value']['end']}"  # type: ignore[index]
            for item in times
        )
        text = f"{text}\n[时间解析提示] {hints}"

    return text

