#!/usr/bin/env python3
"""将真实 ACG 压测结果（5 份数据集）转换为 perf-platform 数据包并导入 MongoDB。

构建数据包（需要 duckdb，在压测机 240 的 fast-run 环境中运行）::

    /root/gateway-test/perf-benchmark-fast-run/.venv/bin/python deploy/import_real_runs.py build \\
        --results-root /root/gateway-test/perf-benchmark-fast-run/results \\
        --out /tmp/perf-real-import

导入（需要 pymongo，在 perf-platform 后端容器内运行）::

    python deploy/import_real_runs.py import --data-dir /tmp/perf-real-import

说明：
- 指标、计数、SLO 与单请求轨迹均只保留各压测点的 hold 窗口（爬坡 20s 后持续 60s）；
- `perf_benchmarks.trace_file` 指向 `TRACE_STORAGE_DIR/<run_id>/<benchmark_id>.parquet`；
- 原始数据缺少的运行期资源、节点名与逐请求 ITL P99 均为空，不做伪造。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RAMP_UP_S = 20.0
HOLD_S = 60.0
BUCKET_S = 10.0

BUILD_INFO = {
    "product": "ACG",
    "version": "3.2.0_P",
    "build_time": "20261210235839560",
    "git_branch": "release-acg-3.2.0-p",
    "git_commit_id": "fbb7519a-c7edd7ce",
}

SLO_POLICY = {
    "tier": "L1",
    "default": {"p90_acg_overhead_ms": 1000.0, "success_rate_min": 1.0},
    "by_input": {},
}

INPUTS: dict[str, dict[str, Any]] = {
    "1k": {"label": "1K:1K", "key": "1k_1k", "input_tokens": 1024, "output_tokens": 1024},
    "70k": {"label": "70K:1K", "key": "70k_1k", "input_tokens": 71680, "output_tokens": 1024},
    "300k": {"label": "300K:1K", "key": "300k_1k", "input_tokens": 307200, "output_tokens": 1024},
}

ROUTE_META: dict[str, dict[str, Any]] = {
    "direct": {
        "access_path": "direct",
        "router_type": "direct",
        "algorithm": None,
        "config": {},
        "slug": "direct",
    },
    "agg": {
        "access_path": "gateway",
        "router_type": "aggregate",
        "algorithm": "round_robin",
        "config": {"policy": "round_robin"},
        "slug": "aggregate_round_robin",
    },
    "semantic": {
        "access_path": "gateway",
        "router_type": "semantic",
        "algorithm": "cost_first",
        "config": {"policy": "cost_first"},
        "slug": "semantic_cost_first",
    },
}

DATASETS: list[dict[str, Any]] = [
    {
        "dataset_id": "direct",
        "run_id": "run-20261213-direct",
        "short": "direct",
        "deploy_mode": "single",
        "rel_dir": "acg-baseline-20261213",
        "kind": "baseline",
        "routes": ["direct"],
    },
    {
        "dataset_id": "cluster_r1",
        "run_id": "run-20261214-cluster-r1",
        "short": "c3r1",
        "deploy_mode": "cluster",
        "rel_dir": "acg-3node-aggregate-semantic-20261214",
        "kind": "gateway",
        "repeat": 1,
        "routes": ["agg", "semantic"],
    },
    {
        "dataset_id": "cluster_r2",
        "run_id": "run-20261214-cluster-r2",
        "short": "c3r2",
        "deploy_mode": "cluster",
        "rel_dir": "acg-3node-aggregate-semantic-20261214",
        "kind": "gateway",
        "repeat": 2,
        "routes": ["agg", "semantic"],
    },
    {
        "dataset_id": "single137_r1",
        "run_id": "run-20261215-single137-r1",
        "short": "s137r1",
        "deploy_mode": "single",
        "rel_dir": "acg-137-aggregate-semantic-20261215",
        "kind": "gateway",
        "repeat": 1,
        "routes": ["agg", "semantic"],
    },
    {
        "dataset_id": "single137_r2",
        "run_id": "run-20261215-single137-r2",
        "short": "s137r2",
        "deploy_mode": "single",
        "rel_dir": "acg-137-aggregate-semantic-20261215",
        "kind": "gateway",
        "repeat": 2,
        "routes": ["agg", "semantic"],
    },
]

CONC_DIR_RE = re.compile(r"^c(\d+)$")

# perf-platform trace parquet 的 16 个 ACG 生命周期时间戳（µs）列映射
ACG_COLUMN_MAP: list[tuple[str, str]] = [
    ("O0", "x-acg-outer-request-header-time-us"),
    ("OBF", "x-acg-outer-request-body-first-chunk-time-us"),
    ("OBL", "x-acg-outer-request-body-last-chunk-time-us"),
    ("OLF", "x-acg-outer-request-body-first-chunk-at-last-plugin-time-us"),
    ("OLL", "x-acg-outer-request-body-last-chunk-at-last-plugin-time-us"),
    ("O1", "x-acg-outer-upstream-send-time-us"),
    ("I0", "x-acg-inner-request-header-time-us"),
    ("IBF", "x-acg-inner-request-body-first-chunk-time-us"),
    ("IBL", "x-acg-inner-request-body-last-chunk-time-us"),
    ("ILF", "x-acg-inner-request-body-first-chunk-at-last-plugin-time-us"),
    ("ILL", "x-acg-inner-request-body-last-chunk-at-last-plugin-time-us"),
    ("I1", "x-acg-inner-upstream-send-time-us"),
    ("I2", "x-acg-inner-upstream-first-chunk-time-us"),
    ("I3", "x-acg-inner-downstream-first-chunk-time-us"),
    ("O2", "x-acg-outer-upstream-first-chunk-time-us"),
    ("O3", "x-acg-outer-downstream-first-chunk-time-us"),
]

QUEUE_EXPR = '"x-acg-inner-upstream-send-time-us" - "x-acg-outer-request-header-time-us"'
RESP_EXPR = (
    '"x-acg-outer-downstream-first-chunk-time-us" '
    '- "x-acg-inner-upstream-first-chunk-time-us"'
)
TIME_EXPR = "COALESCE(started_ns, admitted_ns)"


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------


def parse_iso_utc(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def to_iso_utc(dt: datetime) -> str:
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat(timespec="milliseconds") + "Z"


def _q(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _metric_value(metrics: dict[str, Any], key: str) -> Any:
    val = metrics.get(key)
    if isinstance(val, dict) and "value" in val:
        return val.get("value")
    return val


def _stats_ms(raw: Any, keep: tuple[str, ...]) -> dict[str, float]:
    if not isinstance(raw, dict):
        return {}
    unit = str(raw.get("unit") or "ms").lower()
    factor = {"s": 1000.0, "ms": 1.0, "us": 0.001}.get(unit, 1.0)
    mapping = (
        ("am", "mean"),
        ("p50", "p50"),
        ("p90", "p90"),
        ("p95", "p95"),
        ("p99", "p99"),
        ("max", "max"),
    )
    out: dict[str, float] = {}
    for src, dst in mapping:
        if dst not in keep or raw.get(src) is None:
            continue
        out[dst] = round(float(raw[src]) * factor, 4)
    return out


def _error_key(http_status: int | None, error: str | None, status: str | None) -> str:
    err = (error or "").strip()
    lower = err.lower()
    if "timeout" in lower:
        return "timeout"
    if "transport" in lower:
        return "transport_error"
    if err.startswith("HTTP ") and ":" in err:
        code = err.split(" ", 1)[1].split(":", 1)[0].strip()
        msg = err.split(":", 1)[1].strip().lower()
        slug = re.sub(r"[^a-z0-9]+", "_", msg).strip("_")
        return f"{code}_{slug}" if slug else code
    if err:
        slug = re.sub(r"[^a-z0-9]+", "_", lower).strip("_")
        return slug or "error"
    if status and status != "succeeded":
        return status
    return f"http_{http_status}" if http_status else "error"


def _round_opt(val: Any, digits: int) -> float | None:
    if val is None:
        return None
    return round(float(val), digits)


# ---------------------------------------------------------------------------
# 时间轴：从 matrix.tsv 读取每个压测点的开始 / 结束时间
# ---------------------------------------------------------------------------


def load_point_times(
    results_root: Path, dataset: dict[str, Any]
) -> dict[tuple[str, str, int], tuple[datetime, datetime]]:
    matrix_path = results_root / dataset["rel_dir"] / "matrix.tsv"
    times: dict[tuple[str, str, int], tuple[datetime, datetime]] = {}
    if not matrix_path.is_file():
        raise FileNotFoundError(f"matrix.tsv not found: {matrix_path}")
    if dataset["kind"] == "baseline":
        starts: dict[tuple[str, str, int], datetime] = {}
        ends: dict[tuple[str, str, int], datetime] = {}
        for line in matrix_path.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) < 5:
                continue
            ts, inp, route, conc, status = parts[0], parts[1], parts[2], parts[3], parts[4]
            if route not in dataset["routes"] or status not in ("START", "OK"):
                continue
            try:
                key = (route, inp, int(conc))
            except ValueError:
                continue
            if status == "START":
                starts[key] = parse_iso_utc(ts)
            else:
                ends[key] = parse_iso_utc(ts)
        for key, started in starts.items():
            if key in ends:
                times[key] = (started, ends[key])
        return times

    with matrix_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            if row.get("status") != "OK":
                continue
            if row.get("route") not in dataset["routes"]:
                continue
            if int(row["repeat"]) != int(dataset["repeat"]):
                continue
            key = (row["route"], row["input"], int(row["concurrency"]))
            times[key] = (
                parse_iso_utc(row["started_at_utc"]),
                parse_iso_utc(row["finished_at_utc"]),
            )
    return times


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def _resolve_hold_window(
    con: Any, parquet_sql: str, summary_admitted: int
) -> tuple[int, int]:
    """与 perf-benchmark-new/scripts/acg_137/collect_acg_137_results.py 保持一致。

    hold_start_ns = min(offered_ns) + 20s；hold_end_ns = min(offered_ns) + 80s。
    高并发闭环轮次中极少数请求的 started_ns 可能早于运行时捕获的 hold 起点，
    若初步计数比 summary hold admitted 多出 <=10 条，则按时间顺序裁掉多出的最早请求。
    """
    min_offered = con.execute(
        f"SELECT MIN(offered_ns) FROM read_parquet({parquet_sql})"
    ).fetchone()[0]
    if min_offered is None:
        raise ValueError("requests.parquet has no offered_ns")
    hold_start_ns = int(min_offered) + int(RAMP_UP_S * 1_000_000_000)
    hold_end_ns = int(min_offered) + int((RAMP_UP_S + HOLD_S) * 1_000_000_000)
    prelim = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet({parquet_sql}) "
            f"WHERE is_final_attempt AND {TIME_EXPR} >= {hold_start_ns} "
            f"AND {TIME_EXPR} <= {hold_end_ns}"
        ).fetchone()[0]
        or 0
    )
    if summary_admitted and prelim > summary_admitted:
        excess = prelim - summary_admitted
        if 0 < excess <= 10:
            cutoff = con.execute(
                f"""
                SELECT MAX(t) FROM (
                    SELECT {TIME_EXPR} AS t
                    FROM read_parquet({parquet_sql})
                    WHERE is_final_attempt AND {TIME_EXPR} >= {hold_start_ns}
                      AND {TIME_EXPR} <= {hold_end_ns}
                    ORDER BY t ASC
                    LIMIT {excess}
                )
                """
            ).fetchone()[0]
            if cutoff is not None:
                candidate_start = int(cutoff) + 1
                candidate_count = int(
                    con.execute(
                        f"SELECT COUNT(*) FROM read_parquet({parquet_sql}) "
                        f"WHERE is_final_attempt AND {TIME_EXPR} >= {candidate_start} "
                        f"AND {TIME_EXPR} <= {hold_end_ns}"
                    ).fetchone()[0]
                    or 0
                )
                if candidate_count == summary_admitted:
                    hold_start_ns = candidate_start
    return hold_start_ns, hold_end_ns


def _build_lifecycle(con: Any, parquet_sql: str, hold_where: str) -> dict[str, Any] | None:
    row = con.execute(
        f"""
        SELECT
            COUNT(*) AS n,
            AVG(req) AS req_mean,
            quantile_cont(req, 0.5) AS req_p50,
            quantile_cont(req, 0.9) AS req_p90,
            quantile_cont(req, 0.99) AS req_p99,
            AVG(resp) AS resp_mean,
            quantile_cont(resp, 0.5) AS resp_p50,
            quantile_cont(resp, 0.9) AS resp_p90,
            quantile_cont(resp, 0.99) AS resp_p99
        FROM (
            SELECT
                ({QUEUE_EXPR}) AS req,
                ({RESP_EXPR}) AS resp
            FROM read_parquet({parquet_sql})
            WHERE {hold_where} AND status = 'succeeded'
              AND "x-acg-outer-request-header-time-us" IS NOT NULL
              AND "x-acg-inner-upstream-send-time-us" IS NOT NULL
              AND "x-acg-outer-downstream-first-chunk-time-us" IS NOT NULL
              AND "x-acg-inner-upstream-first-chunk-time-us" IS NOT NULL
        )
        """
    ).fetchone()
    if not row or not row[0]:
        return None

    def phase(vals: tuple[Any, Any, Any, Any]) -> dict[str, float]:
        return {
            "mean": round(float(vals[0]), 2),
            "p50": round(float(vals[1]), 2),
            "p90": round(float(vals[2]), 2),
            "p99": round(float(vals[3]), 2),
        }

    return {
        "req_to_mock": phase((row[1], row[2], row[3], row[4])),
        "resp_to_perf": phase((row[5], row[6], row[7], row[8])),
    }


def _build_error_info(
    con: Any, parquet_sql: str, hold_where: str
) -> tuple[dict[str, Any], int]:
    rows = con.execute(
        f"""
        SELECT status, http_status, error, COUNT(*) AS cnt
        FROM read_parquet({parquet_sql})
        WHERE {hold_where} AND status <> 'succeeded'
        GROUP BY 1, 2, 3
        ORDER BY cnt DESC
        """
    ).fetchall()
    dist: dict[str, int] = {}
    details: list[dict[str, Any]] = []
    total = 0
    for status, http_status, error, cnt in rows:
        cnt = int(cnt or 0)
        total += cnt
        key = _error_key(http_status, error, status)
        dist[key] = dist.get(key, 0) + cnt
        code: Any = int(http_status) if http_status is not None else (error or status)
        details.append({"code": code, "msg": error or status, "count": cnt})
    return {"dist": dist, "details": details}, total


def _build_buckets(
    con: Any,
    parquet_sql: str,
    hold_start_ns: int,
    hold_end_ns: int,
    hold_where: str,
    occupancy_sql: str | None,
    is_direct: bool,
) -> list[dict[str, Any]]:
    bucket_count = int(round((hold_end_ns - hold_start_ns) / 1e9 / BUCKET_S))
    if bucket_count <= 0:
        return []
    span_ns = int(BUCKET_S * 1_000_000_000)
    gw_expr = f"(({QUEUE_EXPR}) + ({RESP_EXPR})) / 1000.0"
    bucket_expr = f"""LEAST(
                {bucket_count - 1},
                GREATEST(
                    0,
                    CAST(floor(({TIME_EXPR} - {hold_start_ns}) / {span_ns}.0) AS INTEGER)
                )
            )"""
    row = con.execute(
        f"""
        SELECT
            {bucket_expr} AS b,
            SUM(CASE WHEN status = 'succeeded' THEN 1 ELSE 0 END) AS succ_cnt,
            SUM(CASE WHEN status <> 'succeeded' THEN 1 ELSE 0 END) AS err_cnt,
            quantile_cont(
                CASE WHEN status = 'succeeded' THEN ttft_s * 1000.0 END, 0.5
            ) AS p50_ttft_ms,
            quantile_cont(
                CASE WHEN status = 'succeeded' THEN ttft_s * 1000.0 END, 0.9
            ) AS p90_ttft_ms,
            quantile_cont(
                CASE WHEN status = 'succeeded' THEN ttft_s * 1000.0 END, 0.99
            ) AS p99_ttft_ms,
            quantile_cont(CASE WHEN status = 'succeeded'
                    AND "x-acg-outer-request-header-time-us" IS NOT NULL
                    AND "x-acg-outer-downstream-first-chunk-time-us" IS NOT NULL
                THEN {gw_expr} END, 0.9) AS p90_gw_ms
        FROM read_parquet({parquet_sql})
        WHERE {hold_where}
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    active_conc: dict[int, float] = {}
    if occupancy_sql is not None:
        try:
            occ_bucket_expr = f"""LEAST(
                    {bucket_count - 1},
                    GREATEST(
                        0,
                        CAST(floor((timestamp_ns - {hold_start_ns}) / {span_ns}.0) AS INTEGER)
                    )
                )"""
            occ_rows = con.execute(
                f"""
                SELECT
                    {occ_bucket_expr} AS b,
                    AVG(in_flight) AS avg_conc
                FROM read_parquet({occupancy_sql})
                WHERE timestamp_ns >= {hold_start_ns} AND timestamp_ns < {hold_end_ns}
                GROUP BY 1
                """
            ).fetchall()
            for b, val in occ_rows:
                if val is not None:
                    active_conc[int(b)] = round(float(val), 1)
        except Exception:  # noqa: BLE001 - occupancy 仅用于时间轴参考
            active_conc = {}

    out: list[dict[str, Any]] = []
    by_bucket = {int(r[0]): r for r in row}
    for b in range(bucket_count):
        r = by_bucket.get(b)
        if r is not None:
            succ_cnt = int(r[1] or 0)
            err_cnt = int(r[2] or 0)
            p50, p90, p99, p90_gw = r[3], r[4], r[5], r[6]
        else:
            succ_cnt = err_cnt = 0
            p50 = p90 = p99 = p90_gw = None
        out.append(
            {
                "t_s": round(b * BUCKET_S, 1),
                "phase": "steady",
                "active_conc": active_conc.get(b),
                "rps": round(succ_cnt / BUCKET_S, 4),
                "p50_ttft_ms": _round_opt(p50, 2),
                "p90_ttft_ms": _round_opt(p90, 2),
                "p99_ttft_ms": _round_opt(p99, 2),
                "p90_gw_ms": None if is_direct else _round_opt(p90_gw, 2),
                "err_cnt": err_cnt,
                "cpu_pct": None,
                "mem_gb": None,
            }
        )
    return out


def _write_trace_parquet(
    con: Any,
    parquet_sql: str,
    hold_where: str,
    hold_start_ns: int,
    dest: Path,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    acg_selects = ",\n            ".join(
        f'"{src}" AS "{dst}"' for dst, src in ACG_COLUMN_MAP
    )
    sql = f"""
        COPY (
            SELECT
                session_id AS req_id,
                turn_id AS trace_id,
                round(({TIME_EXPR} - {hold_start_ns}) / 1e9, 3) AS offset_s,
                'steady' AS phase,
                CASE WHEN status = 'succeeded' THEN 'ok' ELSE status END AS status,
                CAST(http_status AS INTEGER) AS http_status,
                error AS error_msg,
                CAST(NULL AS VARCHAR) AS node_loadgen,
                CAST(NULL AS VARCHAR) AS node_outer,
                CAST(NULL AS VARCHAR) AS node_inner,
                CAST(NULL AS VARCHAR) AS node_mock,
                CAST(round(ttft_s * 1e6) AS BIGINT) AS ttft_us,
                CAST(round(e2e_s * 1e6) AS BIGINT) AS e2el_us,
                CAST(NULL AS BIGINT) AS itl_p99_us,
                CASE WHEN "x-acg-outer-request-header-time-us" IS NOT NULL
                          AND "x-acg-inner-upstream-send-time-us" IS NOT NULL
                     THEN {QUEUE_EXPR} END AS req_to_mock_us,
                CASE WHEN "x-acg-inner-upstream-first-chunk-time-us" IS NOT NULL
                          AND "x-acg-outer-downstream-first-chunk-time-us" IS NOT NULL
                     THEN {RESP_EXPR} END AS resp_to_perf_us,
                {acg_selects}
            FROM read_parquet({parquet_sql})
            WHERE {hold_where}
            ORDER BY {TIME_EXPR} ASC, session_id ASC
        ) TO {_q(str(dest))} (FORMAT PARQUET, COMPRESSION ZSTD)
    """
    con.execute(sql)


def _point_dirs(
    results_root: Path, dataset: dict[str, Any]
) -> list[tuple[str, str, int, Path]]:
    out: list[tuple[str, str, int, Path]] = []
    for input_key in INPUTS:
        for route in dataset["routes"]:
            if dataset["kind"] == "baseline":
                base = results_root / dataset["rel_dir"] / input_key / route
            else:
                base = (
                    results_root
                    / dataset["rel_dir"]
                    / f"repeat{dataset['repeat']}"
                    / route
                    / input_key
                )
            if not base.is_dir():
                continue
            for child in sorted(base.iterdir()):
                m = CONC_DIR_RE.match(child.name)
                if not m or not child.is_dir():
                    continue
                conc = int(m.group(1))
                if not (child / "summary.json").is_file() or not (
                    child / "requests.parquet"
                ).is_file():
                    continue
                out.append((route, input_key, conc, child))
    out.sort(key=lambda item: (item[0], list(INPUTS).index(item[1]), item[2]))
    return out


def cmd_build(args: argparse.Namespace) -> None:
    import duckdb  # 延迟导入：import 阶段不需要 duckdb

    results_root = Path(args.results_root)
    out_dir = Path(args.out)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "traces").mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(":memory:")
    runs_docs: list[dict[str, Any]] = []
    benchmarks: list[dict[str, Any]] = []
    manifest_datasets: list[dict[str, Any]] = []
    mismatches: list[str] = []

    datasets = DATASETS
    if args.only_dataset:
        wanted = {s.strip() for s in args.only_dataset.split(",") if s.strip()}
        datasets = [d for d in DATASETS if d["dataset_id"] in wanted]
    for dataset in datasets:
        times = load_point_times(results_root, dataset)
        points = _point_dirs(results_root, dataset)
        if args.max_points:
            points = points[: args.max_points]
        if not points:
            raise RuntimeError(f"no points found for dataset {dataset['dataset_id']}")
        run_id = dataset["run_id"]
        trace_dir = out_dir / "traces" / run_id
        trace_dir.mkdir(parents=True, exist_ok=True)
        is_direct = dataset["dataset_id"] == "direct"

        point_started: list[datetime] = []
        point_finished: list[datetime] = []
        trace_rows_total = 0
        for route, input_key, conc, point_dir in points:
            time_key = (route, input_key, conc)
            if time_key not in times:
                raise KeyError(f"matrix.tsv missing time for {dataset['run_id']} {time_key}")
            started_at, finished_at = times[time_key]
            point_started.append(started_at)
            point_finished.append(finished_at)

            summary = json.loads((point_dir / "summary.json").read_text(encoding="utf-8"))
            trial = (summary.get("trials") or [None])[0]
            if not trial:
                raise RuntimeError(f"summary.json has no trial: {point_dir}")
            hold_metrics = (trial.get("windows") or {}).get("hold", {}).get("metrics") or {}
            if not hold_metrics:
                raise RuntimeError(f"summary.json has no hold window metrics: {point_dir}")

            admitted = int(_metric_value(hold_metrics, "admitted") or 0)
            succeeded = int(_metric_value(hold_metrics, "succeeded") or 0)
            failed = int(_metric_value(hold_metrics, "failed") or 0)
            cancelled = int(_metric_value(hold_metrics, "cancelled") or 0)
            success_rate = _metric_value(hold_metrics, "success_rate")
            if success_rate is None and admitted > 0:
                success_rate = round(succeeded / admitted, 6)

            parquet = point_dir / "requests.parquet"
            parquet_sql = _q(str(parquet))
            hold_start_ns, hold_end_ns = _resolve_hold_window(con, parquet_sql, admitted)
            hold_where = (
                f"is_final_attempt AND {TIME_EXPR} >= {hold_start_ns} "
                f"AND {TIME_EXPR} <= {hold_end_ns}"
            )

            # 1) 校验 hold 窗口计数与 summary.json 完全一致
            raw = con.execute(
                f"""
                SELECT COUNT(*),
                       SUM(CASE WHEN status = 'succeeded' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END),
                       COUNT(DISTINCT session_id)
                FROM read_parquet({parquet_sql})
                WHERE {hold_where}
                """
            ).fetchone()
            raw_total = int(raw[0] or 0)
            raw_succeeded = int(raw[1] or 0)
            raw_failed = int(raw[2] or 0)
            raw_cancelled = int(raw[3] or 0)
            raw_unique = int(raw[4] or 0)
            if (
                raw_total != admitted
                or raw_succeeded != succeeded
                or raw_failed != failed
                or raw_cancelled != cancelled
            ):
                mismatches.append(
                    f"{run_id}/{route}/{input_key}/c{conc}: summary hold="
                    f"(adm={admitted}, succ={succeeded}, fail={failed}, canc={cancelled}) "
                    f"raw=({raw_total}, {raw_succeeded}, {raw_failed}, {raw_cancelled})"
                )
            if raw_unique != raw_total:
                mismatches.append(
                    f"{run_id}/{route}/{input_key}/c{conc}: session_id not unique in hold "
                    f"({raw_unique} != {raw_total})"
                )

            # 2) 指标（全部取自 summary.json 的 hold 窗口）
            ttft_ms = _stats_ms(
                hold_metrics.get("ttft"), ("mean", "p50", "p90", "p95", "p99", "max")
            )
            e2el_ms = _stats_ms(hold_metrics.get("e2e"), ("mean", "p50", "p90", "p99"))
            tpot_ms = _stats_ms(hold_metrics.get("tpot"), ("mean", "p50", "p90", "p99"))
            itl_ms = _stats_ms(hold_metrics.get("itl"), ("mean", "p50", "p90", "p99", "max"))
            rps = float(_metric_value(hold_metrics, "completed_rps") or 0.0)
            completion_tok_s = float(_metric_value(hold_metrics, "workload_completion") or 0.0)
            prompt_tok_s = float(_metric_value(hold_metrics, "workload_prompt") or 0.0)
            total_tok_s = float(_metric_value(hold_metrics, "workload_total") or 0.0)
            total_completion_tokens = float(
                _metric_value(hold_metrics, "total_completion_tokens") or 0.0
            )
            e2e_mean_ms = e2el_ms.get("mean") or 0.0
            avg_completion_tokens = (
                total_completion_tokens / succeeded if succeeded > 0 else 0.0
            )
            per_req_tok_s = (
                round(avg_completion_tokens / (e2e_mean_ms / 1000.0), 4)
                if e2e_mean_ms > 0 and avg_completion_tokens > 0
                else None
            )
            metrics = {
                "ttft_ms": ttft_ms,
                "e2el_ms": e2el_ms,
                "tpot_ms": tpot_ms,
                "itl_ms": itl_ms,
                "throughput": {
                    "total_tok_s": round(total_tok_s, 4),
                    "completion_tok_s": round(completion_tok_s, 4),
                    "prompt_tok_s": round(prompt_tok_s, 4),
                    "per_req_tok_s": per_req_tok_s,
                    "rps": round(rps, 6),
                },
            }

            # 3) ACG 生命周期聚合（仅经网关的点；直连为 null）
            acg_lifecycle = None
            if not is_direct and route != "direct":
                acg_lifecycle = _build_lifecycle(con, parquet_sql, hold_where)

            # 4) 错误分布
            errors, error_total = _build_error_info(con, parquet_sql, hold_where)
            if error_total != failed + cancelled:
                mismatches.append(
                    f"{run_id}/{route}/{input_key}/c{conc}: error rows {error_total} "
                    f"!= failed+cancelled {failed + cancelled}"
                )

            # 5) 10s 时序分桶 + active_conc
            occupancy_sql = (
                _q(str(point_dir / "occupancy.parquet"))
                if (point_dir / "occupancy.parquet").is_file()
                else None
            )
            buckets = _build_buckets(
                con,
                parquet_sql,
                hold_start_ns,
                hold_end_ns,
                hold_where,
                occupancy_sql,
                is_direct or route == "direct",
            )

            # 6) 写入单请求轨迹 Parquet（仅 hold 窗口）
            input_meta = INPUTS[input_key]
            route_meta = ROUTE_META[route]
            testcase_id = f"acg_direct_{input_meta['key']}" if route == "direct" else (
                f"acg_gw_{route_meta['slug']}_{input_meta['key']}"
            )
            benchmark_id = f"bm-{dataset['short']}-{testcase_id}-c{conc}"
            trace_path = trace_dir / f"{benchmark_id}.parquet"
            _write_trace_parquet(
                con, parquet_sql, hold_where, hold_start_ns, trace_path
            )
            trace_count = int(
                con.execute(
                    f"SELECT COUNT(*) FROM read_parquet({_q(str(trace_path))})"
                ).fetchone()[0]
                or 0
            )
            if trace_count != raw_total:
                mismatches.append(
                    f"{run_id}/{benchmark_id}: trace rows {trace_count} != hold rows {raw_total}"
                )
            trace_rows_total += trace_count

            duration_s = round((finished_at - started_at).total_seconds(), 3)
            benchmarks.append(
                {
                    "benchmark_id": benchmark_id,
                    "run_id": run_id,
                    "testcase_id": testcase_id,
                    "routing": {
                        "access_path": route_meta["access_path"],
                        "router_type": route_meta["router_type"],
                        "algorithm": route_meta["algorithm"],
                        "config": route_meta["config"],
                    },
                    "workload": {
                        "input_tokens": input_meta["input_tokens"],
                        "output_tokens": input_meta["output_tokens"],
                        "label": input_meta["label"],
                        "concurrency": conc,
                    },
                    "window": {
                        "started_at": to_iso_utc(started_at),
                        "finished_at": to_iso_utc(finished_at),
                        "duration_s": duration_s,
                        "steady_start_s": RAMP_UP_S,
                        "steady_end_s": RAMP_UP_S + HOLD_S,
                    },
                    "counts": {
                        "total": admitted,
                        "succeeded": succeeded,
                        "failed": failed,
                        "cancelled": cancelled,
                        "success_rate": (
                            round(float(success_rate), 6)
                            if success_rate is not None
                            else None
                        ),
                    },
                    "metrics": metrics,
                    "acg_lifecycle_us": acg_lifecycle,
                    "resources": {
                        "cpu_avg_pct": None,
                        "cpu_peak_pct": None,
                        "mem_peak_mb": None,
                        "net_in_mbps": None,
                        "net_out_mbps": None,
                        "active_fds_peak": None,
                    },
                    "errors": errors,
                    "time_buckets": buckets,
                    "by_node": [],
                    "trace_file": {
                        "path": f"{run_id}/{benchmark_id}.parquet",
                        "format": "parquet",
                        "total_count": trace_count,
                        "size_bytes": trace_path.stat().st_size,
                    },
                    "extra": {},
                }
            )

        runs_docs.append(
            {
                "run_id": run_id,
                "build_info": dict(BUILD_INFO),
                "deploy_mode": dataset["deploy_mode"],
                "is_baseline": False,
                "test_mode": "step_steady",
                "mode_config": {
                    "ramp_up_s": RAMP_UP_S,
                    "steady_s": HOLD_S,
                    "cooldown_s": 0,
                },
                "env": {},
                "slo": SLO_POLICY,
                "started_at": to_iso_utc(min(point_started)),
                "finished_at": to_iso_utc(max(point_finished)),
            }
        )
        manifest_datasets.append(
            {
                "dataset_id": dataset["dataset_id"],
                "run_id": run_id,
                "deploy_mode": dataset["deploy_mode"],
                "rel_dir": dataset["rel_dir"],
                "repeat": dataset.get("repeat"),
                "point_count": len(points),
                "trace_rows": trace_rows_total,
            }
        )
        print(
            f"[build] {dataset['dataset_id']}: {len(points)} points, "
            f"{trace_rows_total} trace rows",
            flush=True,
        )

    if mismatches:
        print("\n[build] validation mismatches:", file=sys.stderr)
        for item in mismatches:
            print("  -", item, file=sys.stderr)
        raise SystemExit(1)

    (out_dir / "perf_runs.json").write_text(
        json.dumps(runs_docs, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (out_dir / "perf_benchmarks.jsonl").open("w", encoding="utf-8") as fh:
        for doc in benchmarks:
            fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
    manifest = {
        "generated_at": to_iso_utc(datetime.now(timezone.utc)),
        "build_info": BUILD_INFO,
        "slo": SLO_POLICY,
        "datasets": manifest_datasets,
        "run_count": len(runs_docs),
        "benchmark_count": len(benchmarks),
        "trace_rows": sum(d["trace_rows"] for d in manifest_datasets),
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    con.close()
    print(
        f"[build] OK: {len(runs_docs)} runs, {len(benchmarks)} benchmarks, "
        f"{manifest['trace_rows']} trace rows -> {out_dir}"
    )


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


def _parse_dt_field(value: Any) -> Any:
    if isinstance(value, str):
        return parse_iso_utc(value)
    return value


def cmd_import(args: argparse.Namespace) -> None:
    from pymongo import MongoClient  # 延迟导入：build 阶段不需要 pymongo

    data_dir = Path(args.data_dir)
    runs_docs = json.loads((data_dir / "perf_runs.json").read_text(encoding="utf-8"))
    benchmarks = [
        json.loads(line)
        for line in (data_dir / "perf_benchmarks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for run in runs_docs:
        run["started_at"] = _parse_dt_field(run.get("started_at"))
        run["finished_at"] = _parse_dt_field(run.get("finished_at"))
    for bm in benchmarks:
        window = bm.get("window") or {}
        if window.get("started_at") is not None:
            window["started_at"] = _parse_dt_field(window["started_at"])
        if window.get("finished_at") is not None:
            window["finished_at"] = _parse_dt_field(window["finished_at"])

    mongo_uri = args.mongo_uri or os.environ.get("MONGO_URI")
    if not mongo_uri:
        raise SystemExit("missing --mongo-uri / MONGO_URI")
    mongo_db = args.mongo_db or os.environ.get("MONGO_DB") or "perf_db"
    traces_dir = Path(
        args.traces_dir
        or os.environ.get("TRACE_STORAGE_DIR")
        or "/app/data/traces"
    )

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
    client.admin.command("ping")
    db = client[mongo_db]

    # 先替换 trace 文件内容（保持挂载目录本身不变，仅清理其内部）
    src_traces = data_dir / "traces"
    if not src_traces.is_dir():
        raise SystemExit(f"traces dir missing in data package: {src_traces}")
    traces_dir.mkdir(parents=True, exist_ok=True)
    for item in traces_dir.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    shutil.copytree(src_traces, traces_dir, dirs_exist_ok=True)
    copied = sum(1 for p in traces_dir.rglob("*.parquet"))
    print(f"[import] copied {copied} trace parquet files to {traces_dir}")

    # 全量替换两张表
    db.perf_runs.delete_many({})
    db.perf_benchmarks.delete_many({})
    if runs_docs:
        db.perf_runs.insert_many(runs_docs)
    if benchmarks:
        db.perf_benchmarks.insert_many(benchmarks)

    print(
        f"[import] done: perf_runs={db.perf_runs.count_documents({})}, "
        f"perf_benchmarks={db.perf_benchmarks.count_documents({})}"
    )
    client.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    build_parser = sub.add_parser("build", help="构建导入数据包（JSON + trace Parquet）")
    build_parser.add_argument("--results-root", required=True, help="240 上的 results 根目录")
    build_parser.add_argument("--out", required=True, help="输出数据包目录")
    build_parser.add_argument(
        "--only-dataset",
        default="",
        help="仅构建指定 dataset_id（逗号分隔，调试用；默认全部）",
    )
    build_parser.add_argument(
        "--max-points",
        type=int,
        default=0,
        help="每个数据集最多构建的压测点数（调试用；默认 0 表示全部）",
    )
    build_parser.set_defaults(func=cmd_build)

    import_parser = sub.add_parser("import", help="将数据包导入 MongoDB 与 traces 目录")
    import_parser.add_argument("--data-dir", required=True, help="build 生成的数据包目录")
    import_parser.add_argument("--mongo-uri", default=None)
    import_parser.add_argument("--mongo-db", default=None)
    import_parser.add_argument("--traces-dir", default=None)
    import_parser.set_defaults(func=cmd_import)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
