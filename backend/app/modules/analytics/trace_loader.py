"""On-demand reader for server-persisted trace files (Parquet via DuckDB + .jsonl.gz fallback)."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import duckdb

from app.modules.analytics.schemas import RequestTraceItem, TraceClientUs, TraceNodes

ACG_KEYS = (
    "O0",
    "OBF",
    "OBL",
    "OLF",
    "OLL",
    "O1",
    "I0",
    "IBF",
    "IBL",
    "ILF",
    "ILL",
    "I1",
    "I2",
    "I3",
    "O2",
    "O3",
)


def resolve_trace_file_path(storage_dir: str, rel_path: str) -> Path | None:
    """Resolve rel_path safely within storage_dir to prevent path traversal."""
    if not rel_path or Path(rel_path).is_absolute():
        return None
    base = Path(storage_dir).resolve()
    target = (base / rel_path).resolve()
    if not target.is_relative_to(base):
        return None
    return target


def trace_file_exists(storage_dir: str, rel_path: str | None) -> bool:
    if not rel_path:
        return False
    resolved = resolve_trace_file_path(storage_dir, rel_path)
    return resolved is not None and resolved.is_file()


def _query_parquet(
    resolved: Path,
    *,
    status: str | None = None,
    phase: str | None = None,
    node: str | None = None,
    q: str | None = None,
    min_ttft_ms: float | None = None,
    sort_by: str = "ttft",
    page: int = 1,
    page_size: int = 30,
) -> tuple[int, list[RequestTraceItem]]:
    where_clauses: list[str] = []
    params: list[Any] = [str(resolved)]

    if status and status != "all":
        if status == "error":
            where_clauses.append("status != 'ok'")
        else:
            where_clauses.append("status = ?")
            params.append(status)

    if phase and phase != "all":
        where_clauses.append("phase = ?")
        params.append(phase)

    if node and node != "all":
        where_clauses.append("(node_outer = ? OR node_inner = ? OR node_mock = ?)")
        params.extend([node, node, node])

    if min_ttft_ms is not None:
        where_clauses.append("ttft_us >= ?")
        params.append(int(round(min_ttft_ms * 1000)))

    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        where_clauses.append(
            "("
            "lower(coalesce(req_id, '')) LIKE ? OR "
            "lower(coalesce(trace_id, '')) LIKE ? OR "
            "lower(coalesce(error_msg, '')) LIKE ? OR "
            "lower(coalesce(node_outer, '')) LIKE ? OR "
            "lower(coalesce(node_inner, '')) LIKE ?"
            ")"
        )
        params.extend([like, like, like, like, like])

    where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    order_map = {
        "ttft": "ttft_us DESC NULLS LAST, req_id ASC",
        "req_to_mock": "req_to_mock_us DESC NULLS LAST, req_id ASC",
        "resp_to_perf": "resp_to_perf_us DESC NULLS LAST, req_id ASC",
        "e2el": "e2el_us DESC NULLS LAST, req_id ASC",
        "offset": "offset_s ASC NULLS LAST, req_id ASC",
    }
    order_sql = order_map.get(sort_by, order_map["ttft"])
    offset = max(0, (page - 1) * page_size)

    con = duckdb.connect(":memory:")
    try:
        total_row = con.execute(
            f"SELECT COUNT(*) FROM read_parquet(?){where_sql}",
            params,
        ).fetchone()
        total = int(total_row[0]) if total_row else 0

        select_sql = (
            "SELECT req_id, trace_id, offset_s, phase, status, http_status, error_msg, "
            "node_loadgen, node_outer, node_inner, node_mock, "
            "ttft_us, e2el_us, itl_p99_us, req_to_mock_us, resp_to_perf_us, "
            "O0, OBF, OBL, OLF, OLL, O1, I0, IBF, IBL, ILF, ILL, I1, I2, I3, O2, O3 "
            f"FROM read_parquet(?){where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?"
        )
        rows = con.execute(select_sql, [*params, page_size, offset]).fetchall()
    finally:
        con.close()

    items: list[RequestTraceItem] = []
    for row in rows:
        acg_vals = row[16:32]
        has_any_acg = any(v is not None for v in acg_vals)
        acg_dict = (
            {
                k: (int(v) if v is not None else None)
                for k, v in zip(ACG_KEYS, acg_vals, strict=True)
            }
            if has_any_acg
            else None
        )
        items.append(
            RequestTraceItem(
                req_id=str(row[0] or ""),
                trace_id=row[1],
                offset_s=float(row[2] or 0.0),
                phase=str(row[3] or "steady"),
                status=str(row[4] or "ok"),
                http_status=int(row[5]) if row[5] is not None else None,
                error_msg=row[6],
                nodes=TraceNodes(
                    loadgen=row[7],
                    outer=row[8],
                    inner=row[9],
                    mock=row[10],
                ),
                client_us=TraceClientUs(
                    ttft=int(row[11]) if row[11] is not None else None,
                    e2el=int(row[12]) if row[12] is not None else None,
                    itl_p99=int(row[13]) if row[13] is not None else None,
                ),
                req_to_mock_us=int(row[14]) if row[14] is not None else None,
                resp_to_perf_us=int(row[15]) if row[15] is not None else None,
                acg_us=acg_dict,
            )
        )
    return total, items


def _query_jsonl(
    resolved: Path,
    *,
    status: str | None = None,
    phase: str | None = None,
    node: str | None = None,
    q: str | None = None,
    min_ttft_ms: float | None = None,
    sort_by: str = "ttft",
    page: int = 1,
    page_size: int = 30,
) -> tuple[int, list[RequestTraceItem]]:
    matched: list[RequestTraceItem] = []
    opener = gzip.open if resolved.suffix == ".gz" else open
    needle = q.strip().lower() if q else ""

    with opener(resolved, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            item_status = str(raw.get("status") or "ok")
            if status and status != "all":
                if status == "error" and item_status == "ok":
                    continue
                if status != "error" and item_status != status:
                    continue
            if phase and phase != "all" and raw.get("phase") != phase:
                continue
            nodes = raw.get("nodes") or {}
            if (
                node
                and node != "all"
                and node not in (nodes.get("outer"), nodes.get("inner"), nodes.get("mock"))
            ):
                continue
            client = raw.get("client_us") or {}
            ttft_us = client.get("ttft")
            if min_ttft_ms is not None and (
                ttft_us is None or float(ttft_us) / 1000.0 < min_ttft_ms
            ):
                continue
            if needle:
                hay = " ".join(
                    str(x or "")
                    for x in (
                        raw.get("req_id"),
                        raw.get("trace_id"),
                        raw.get("error_msg"),
                        nodes.get("outer"),
                        nodes.get("inner"),
                    )
                ).lower()
                if needle not in hay:
                    continue

            acg = raw.get("acg_us")
            req_to_mock = raw.get("req_to_mock_us")
            resp_to_perf = raw.get("resp_to_perf_us")
            if isinstance(acg, dict):
                if req_to_mock is None and acg.get("I1") is not None and acg.get("O0") is not None:
                    req_to_mock = int(acg["I1"]) - int(acg["O0"])
                if resp_to_perf is None and acg.get("O3") is not None and acg.get("I2") is not None:
                    resp_to_perf = int(acg["O3"]) - int(acg["I2"])

            matched.append(
                RequestTraceItem(
                    req_id=str(raw.get("req_id") or ""),
                    trace_id=raw.get("trace_id"),
                    offset_s=float(raw.get("offset_s") or 0.0),
                    phase=str(raw.get("phase") or "steady"),
                    status=item_status,
                    http_status=raw.get("http_status"),
                    error_msg=raw.get("error_msg"),
                    nodes=TraceNodes.model_validate(nodes),
                    client_us=TraceClientUs(
                        ttft=client.get("ttft"),
                        e2el=client.get("e2el"),
                        itl_p99=client.get("itl_p99"),
                    ),
                    req_to_mock_us=req_to_mock,
                    resp_to_perf_us=resp_to_perf,
                    acg_us=acg,
                )
            )

    def _sort_key(it: RequestTraceItem) -> tuple[float, str]:
        if sort_by == "ttft":
            return (-(float(it.client_us.ttft or 0)), it.req_id)
        if sort_by == "req_to_mock":
            return (-(float(it.req_to_mock_us or 0)), it.req_id)
        if sort_by == "resp_to_perf":
            return (-(float(it.resp_to_perf_us or 0)), it.req_id)
        if sort_by == "e2el":
            return (-(float(it.client_us.e2el or 0)), it.req_id)
        return (it.offset_s, it.req_id)

    matched.sort(key=_sort_key)
    total = len(matched)
    start = max(0, (page - 1) * page_size)
    return total, matched[start : start + page_size]


def load_traces_paginated(
    storage_dir: str,
    rel_path: str,
    *,
    file_format: str | None = None,
    status: str | None = None,
    phase: str | None = None,
    node: str | None = None,
    q: str | None = None,
    min_ttft_ms: float | None = None,
    sort_by: str = "ttft",
    page: int = 1,
    page_size: int = 30,
) -> tuple[int, list[RequestTraceItem]]:
    resolved = resolve_trace_file_path(storage_dir, rel_path)
    if resolved is None or not resolved.is_file():
        raise FileNotFoundError(f"Trace file not found: {rel_path}")

    fmt = (file_format or "").lower()
    if fmt == "parquet" or resolved.suffix.lower() == ".parquet":
        return _query_parquet(
            resolved,
            status=status,
            phase=phase,
            node=node,
            q=q,
            min_ttft_ms=min_ttft_ms,
            sort_by=sort_by,
            page=page,
            page_size=page_size,
        )
    return _query_jsonl(
        resolved,
        status=status,
        phase=phase,
        node=node,
        q=q,
        min_ttft_ms=min_ttft_ms,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
