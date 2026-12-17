"""Generate Zstd-compressed Parquet cold trace files for seeded perf_benchmarks.

Each Parquet file stores full per-request 16-timestamp ACG lifecycle records so
perf-platform can query any trace_id / slow / error slice on demand via DuckDB.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import duckdb
from pymongo import MongoClient


def build_acg16_row(base_us: int, opts: dict[str, Any]) -> dict[str, int]:
    o0 = base_us
    obf = o0 + 450
    obl = obf + opts["outer_body_us"]
    if opts["outer_buffering"]:
        olf = obl + int(opts["outer_plugin_us"] * 0.72)
        oll = olf + int(opts["outer_plugin_us"] * 0.14)
        o1 = oll + int(opts["outer_plugin_us"] * 0.14)
    else:
        o1 = obf + int(opts["outer_plugin_us"] * 0.25)
        olf = obf + int(opts["outer_plugin_us"] * 0.45)
        oll = obl + int(opts["outer_plugin_us"] * 0.35)

    i0 = o1 + opts["hop_us"] + opts["clock_skew_us"]
    ibf = i0 + 380
    ibl = ibf + opts["inner_body_us"]
    if opts["inner_buffering"]:
        ilf = ibl + int(opts["inner_plugin_us"] * 0.72)
        ill = ilf + int(opts["inner_plugin_us"] * 0.14)
        i1 = ill + int(opts["inner_plugin_us"] * 0.14)
    else:
        i1 = ibf + int(opts["inner_plugin_us"] * 0.28)
        ilf = ibf + int(opts["inner_plugin_us"] * 0.45)
        ill = ibl + int(opts["inner_plugin_us"] * 0.35)

    i2 = i1 + opts["mock_header_us"]
    i3 = i2 + opts["inner_resp_us"]
    o2 = i3 + opts["hop_us"] - opts["clock_skew_us"]
    o3 = o2 + opts["outer_resp_us"]
    return {
        "O0": o0,
        "OBF": obf,
        "OBL": obl,
        "OLF": olf,
        "OLL": oll,
        "O1": o1,
        "I0": i0,
        "IBF": ibf,
        "IBL": ibl,
        "ILF": ilf,
        "ILL": ill,
        "I1": i1,
        "I2": i2,
        "I3": i3,
        "O2": o2,
        "O3": o3,
    }


def synthesize_rows(
    bm: dict[str, Any],
    run_doc: dict[str, Any],
    target_count: int,
) -> list[tuple[Any, ...]]:
    routing = bm.get("routing") or {}
    workload = bm.get("workload") or {}
    metrics = bm.get("metrics") or {}
    counts = bm.get("counts") or {}
    acg_lc = bm.get("acg_lifecycle_us")
    is_direct = routing.get("access_path") == "direct" or acg_lc is None
    is_cluster = run_doc.get("deploy_mode") == "cluster"

    bm_id = str(bm["benchmark_id"])
    inp_tokens = int(workload.get("input_tokens") or 1024)
    conc = int(workload.get("concurrency") or 100)
    slow_node_bug = (
        bm.get("run_id") == "run-20261216-3.2.0p-cluster"
        and inp_tokens == 307200
        and conc >= 400
        and not is_direct
    )

    p90_ttft_ms = float((metrics.get("ttft_ms") or {}).get("p90") or 500.0)
    p90_e2el_ms = float((metrics.get("e2el_ms") or {}).get("p90") or 15000.0)
    p99_itl_ms = float((metrics.get("itl_ms") or {}).get("p99") or 40.0)

    req_to_mock_us = int(((acg_lc or {}).get("req_to_mock") or {}).get("p90") or 0)
    resp_to_perf_us = int(((acg_lc or {}).get("resp_to_perf") or {}).get("p90") or 0)

    total_real = max(1, int(counts.get("total") or target_count))
    err_real = int(counts.get("failed") or 0) + int(counts.get("cancelled") or 0)
    err_target = min(target_count // 3, max(0, round((err_real / total_real) * target_count)))
    if err_real > 0 and err_target == 0:
        err_target = min(4, target_count)

    outer_nodes = ["acg-node-01", "acg-node-02", "acg-node-03"] if is_cluster else ["acg-node-01"]
    started_at = (bm.get("window") or {}).get("started_at")
    base_epoch_us = int(started_at.timestamp() * 1_000_000) if started_at else 1797400000000000

    rows: list[tuple[Any, ...]] = []
    for i in range(target_count):
        is_err = i < err_target
        is_slow = (not is_err) and (i < err_target + max(8, target_count // 18))
        offset_s = (
            round(182.0 + (i % 15) * 2.5, 2)
            if (slow_node_bug and (is_err or is_slow))
            else round((i / max(1, target_count)) * 388.0, 2)
        )
        phase = "ramp_up" if offset_s < 60 else ("steady" if offset_s < 360 else "cooldown")
        outer_node = (
            None
            if is_direct
            else (
                "acg-node-03"
                if (slow_node_bug and (is_err or is_slow))
                else outer_nodes[i % len(outer_nodes)]
            )
        )
        inner_node = None if is_direct else outer_nodes[(i + 1) % len(outer_nodes)]

        jitter = 0.80 + ((i * 37) % 39) * 0.01
        mult = 2.1 if is_err else (1.52 if is_slow else jitter)

        if is_direct:
            acg = {k: None for k in (
                "O0", "OBF", "OBL", "OLF", "OLL", "O1",
                "I0", "IBF", "IBL", "ILF", "ILL", "I1",
                "I2", "I3", "O2", "O3",
            )}
            req_to_mock_val = None
            resp_to_perf_val = None
            ttft_us = 30_012_000 if is_err else int(p90_ttft_ms * 1000 * mult * 0.82)
        else:
            o_body = int(max(5000, req_to_mock_us * 0.42 * mult))
            o_plug = int(max(1200, req_to_mock_us * 0.28 * mult))
            i_body = int(max(3000, req_to_mock_us * 0.16 * mult))
            i_plug = int(max(900, req_to_mock_us * 0.14 * mult))
            hop = int(max(600, resp_to_perf_us * 0.12))
            mock_us = int(max(20_000, (p90_ttft_ms * 1000 - req_to_mock_us - resp_to_perf_us) * 0.72 * mult))
            o_resp = int(max(500, resp_to_perf_us * 0.48 * mult))
            i_resp = int(max(400, resp_to_perf_us * 0.40 * mult))
            skew = -1600 if (is_cluster and i % 5 == 0) else 0
            acg = build_acg16_row(
                base_epoch_us + int(offset_s * 1_000_000),
                {
                    "outer_body_us": o_body,
                    "outer_plugin_us": o_plug,
                    "inner_body_us": i_body,
                    "inner_plugin_us": i_plug,
                    "hop_us": hop,
                    "mock_header_us": mock_us,
                    "outer_resp_us": o_resp,
                    "inner_resp_us": i_resp,
                    "outer_buffering": inp_tokens >= 307200 or routing.get("router_type") == "semantic" or (slow_node_bug and outer_node == "acg-node-03"),
                    "inner_buffering": routing.get("router_type") == "semantic",
                    "clock_skew_us": skew,
                },
            )
            req_to_mock_val = int(acg["I1"]) - int(acg["O0"])
            resp_to_perf_val = int(acg["O3"]) - int(acg["I2"])
            gw_total = int(acg["O3"]) - int(acg["O0"])
            sse_gap = int(max(15_000, (p90_ttft_ms * 1000 * 0.12) * jitter))
            ttft_us = 30_012_000 if is_err else (gw_total + sse_gap)

        e2el_us = ttft_us if is_err else int(max(ttft_us + 500_000, p90_e2el_ms * 1000 * (0.86 + (i % 15) * 0.02)))
        itl_p99_us = 0 if is_err else int(p99_itl_ms * 1000 * (1.25 if is_slow else jitter))

        status = ("cancelled" if i % 4 == 0 else "timeout") if is_err else "ok"
        http_status = (499 if status == "cancelled" else 504) if is_err else 200
        err_msg = (
            ("SSE stream cancelled / reset during decode" if status == "cancelled" else f"504 Gateway Timeout on {outer_node or 'mock'} (>30s)")
            if is_err
            else None
        )

        rows.append(
            (
                f"req-{i + 1:05d}",
                f"{bm_id[-14:]}-{i + 1:05d}",
                offset_s,
                phase,
                status,
                http_status,
                err_msg,
                "vm-loadgen-01",
                outer_node,
                inner_node,
                "vm-mock-01",
                ttft_us,
                e2el_us,
                itl_p99_us,
                req_to_mock_val,
                resp_to_perf_val,
                acg["O0"],
                acg["OBF"],
                acg["OBL"],
                acg["OLF"],
                acg["OLL"],
                acg["O1"],
                acg["I0"],
                acg["IBF"],
                acg["IBL"],
                acg["ILF"],
                acg["ILL"],
                acg["I1"],
                acg["I2"],
                acg["I3"],
                acg["O2"],
                acg["O3"],
            )
        )
    return rows


CREATE_SQL = """
CREATE TABLE traces (
    req_id VARCHAR,
    trace_id VARCHAR,
    offset_s DOUBLE,
    phase VARCHAR,
    status VARCHAR,
    http_status INTEGER,
    error_msg VARCHAR,
    node_loadgen VARCHAR,
    node_outer VARCHAR,
    node_inner VARCHAR,
    node_mock VARCHAR,
    ttft_us BIGINT,
    e2el_us BIGINT,
    itl_p99_us BIGINT,
    req_to_mock_us BIGINT,
    resp_to_perf_us BIGINT,
    O0 BIGINT,
    OBF BIGINT,
    OBL BIGINT,
    OLF BIGINT,
    OLL BIGINT,
    O1 BIGINT,
    I0 BIGINT,
    IBF BIGINT,
    IBL BIGINT,
    ILF BIGINT,
    ILL BIGINT,
    I1 BIGINT,
    I2 BIGINT,
    I3 BIGINT,
    O2 BIGINT,
    O3 BIGINT
)
"""


FLAGSHIP_RUN_IDS = {
    "run-20261210-3.1.0p-single",
    "run-20261215-3.2.0p-single",
    "run-20261212-3.1.0p-cluster",
    "run-20261216-3.2.0p-cluster",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate demo Parquet cold trace files.")
    parser.add_argument(
        "--mongo-uri",
        default=os.environ.get(
            "MONGO_URI",
            "mongodb://admin:change_me_123@127.0.0.1:27017/perf_db?authSource=admin",
        ),
    )
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "perf_db"))
    parser.add_argument("--out", default="../data/traces")
    parser.add_argument("--per-point", type=int, default=400)
    parser.add_argument("--archive-per-point", type=int, default=120)
    args = parser.parse_args()

    out_root = Path(args.out).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    client: MongoClient[dict[str, Any]] = MongoClient(args.mongo_uri)
    db = client[args.db]
    runs_map = {r["run_id"]: r for r in db["perf_runs"].find({})}

    written = 0
    con = duckdb.connect(":memory:")
    con.execute(CREATE_SQL)
    for bm in db["perf_benchmarks"].find({}):
        tf = bm.get("trace_file") or {}
        rel_path = tf.get("path")
        if not rel_path:
            continue
        target_path = (out_root / rel_path).resolve()
        if not target_path.is_relative_to(out_root):
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)

        run_id = str(bm["run_id"])
        run_doc = runs_map.get(run_id, {})
        row_count = args.per_point if run_id in FLAGSHIP_RUN_IDS else args.archive_per_point
        rows = synthesize_rows(bm, run_doc, row_count)

        con.execute("DELETE FROM traces")
        con.executemany(
            "INSERT INTO traces VALUES (" + ",".join(["?"] * 32) + ")",
            rows,
        )
        escaped = str(target_path).replace("'", "''")
        con.execute(f"COPY traces TO '{escaped}' (FORMAT PARQUET, COMPRESSION ZSTD)")

        size_bytes = target_path.stat().st_size
        db["perf_benchmarks"].update_one(
            {"_id": bm["_id"]},
            {
                "$set": {
                    "trace_file.total_count": len(rows),
                    "trace_file.size_bytes": size_bytes,
                }
            },
        )
        written += 1

    con.close()
    print(f"Generated {written} Zstd Parquet trace files under {out_root}")


if __name__ == "__main__":
    main()
