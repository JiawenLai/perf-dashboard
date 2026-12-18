"""Exercise the standalone deployment script without writing to the platform database."""

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import duckdb
import pytest
from pymongo import MongoClient

script = Path(__file__).resolve().parents[2] / "deploy" / "import_real_runs.py"
spec = importlib.util.spec_from_file_location("import_real_runs", script)
assert spec and spec.loader
loader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loader)


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def make_results(folder, version=None, gateway=False):
    folder.mkdir(parents=True)
    rows = []
    if gateway:
        rows.append("repeat\troute\tinput\tconcurrency\tstatus\tstarted_at_utc\tfinished_at_utc")
    with duckdb.connect(":memory:") as con:
        for n in (10, 20):
            start, end = f"2026-12-17T00:{n}:00Z", f"2026-12-17T00:{n+1}:30Z"
            if gateway:
                rows.append(f"1\tagg\t1k\t{n}\tOK\t{start}\t{end}")
                directory = folder / "repeat1" / "agg" / "1k" / f"c{n}"
            else:
                rows.extend([f"{start}\t1k\tdirect\t{n}\tSTART", f"{end}\t1k\tdirect\t{n}\tOK"])
                directory = folder / "1k" / "direct" / f"c{n}"
            directory.mkdir(parents=True)
            meta = {"build_info": {"version": version}} if version else {}
            metrics = {"admitted": 1, "succeeded": 1}
            trial = {"windows": {"hold": {"metrics": metrics}}}
            write_json(directory / "summary.json", {
                "version": "schema-1", "metadata": meta, "trials": [trial],
            })
            columns = ", ".join(
                f'{i}::BIGINT AS "{name}"' for i, (_, name) in enumerate(loader.ACG_COLUMN_MAP)
            )
            con.execute(f"""
                COPY (SELECT 0::BIGINT offered_ns, 21000000000 started_ns, 0::BIGINT admitted_ns,
                    true is_final_attempt, 'succeeded' AS status, 'test' AS session_id,
                    'test' AS turn_id, 200 http_status, NULL::VARCHAR AS error,
                    0.2 ttft_s, 2.0 e2e_s, {columns})
                TO '{directory / "requests.parquet"}' (FORMAT PARQUET)
            """)
    (folder / "matrix.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def build(root, out, version=None, limit=0):
    loader.cmd_build(Namespace(
        results_root=root, out=out, version=version, deploy_mode=None,
        only_dataset="", max_points=limit,
    ))
    return loader._load_package(out)


def test_build_version_sources_and_ids(tmp_path):
    root = tmp_path / "results"
    make_results(root / "acg-baseline-20261213")
    with pytest.raises(ValueError, match="缺少产品版本"):
        build(root, tmp_path / "missing")
    legacy, _ = build(root, tmp_path / "legacy", "3.2.0_P")
    assert list(legacy) == ["run-20261213-direct"]
    direct = root / "acg-baseline-20261213" / "build_info.json"
    write_json(direct, {"version": "3.4.0_DEV", "git_branch": "dev"})
    make_results(root / "acg-cluster-latest", "3.5.0_RC", gateway=True)
    runs, points = build(root, tmp_path / "mixed")
    assert len(runs) == 2 and len(points) == 4
    assert set(runs).isdisjoint(legacy)
    assert {r["build_info"]["version"] for r in runs.values()} == {"3.4.0_DEV", "3.5.0_RC"}
    again, _ = build(root, tmp_path / "again", limit=1)
    assert again.keys() == runs.keys()
    with pytest.raises(ValueError, match="空的输出目录"):
        build(root, tmp_path / "mixed")
    with pytest.raises(ValueError, match="version 冲突"):
        build(root, tmp_path / "bad", "wrong")


def test_preflight_rejects_invalid_package(tmp_path):
    root = tmp_path / "results"
    make_results(root, "3.4.0_DEV")
    out = tmp_path / "package"
    _, points = build(root, out)
    trace = next(iter(points.values()))["trace_file"]
    trace_path = out / "traces" / trace["path"]
    trace_path.write_bytes(b"x" * trace["size_bytes"])
    with pytest.raises(ValueError, match="轨迹校验失败"):
        loader._load_package(out)
    trace["path"] = "../escape.parquet"
    (out / "perf_benchmarks.jsonl").write_text(json.dumps(next(iter(points.values())), default=str))
    with pytest.raises(ValueError, match="非法轨迹路径"):
        loader._load_package(out)


@pytest.fixture
def mongo(tmp_path):
    executable = os.getenv("TEST_MONGOD") or shutil.which("mongod")
    if not executable:
        pytest.skip("Set TEST_MONGOD to run the isolated MongoDB integration test")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    dbpath = tmp_path / "db"
    dbpath.mkdir()
    with subprocess.Popen([
        executable, "--dbpath", str(dbpath), "--port", str(port), "--bind_ip", "127.0.0.1",
        "--nounixsocket", "--logpath", str(tmp_path / "mongod.log"),
    ]) as process, MongoClient("127.0.0.1", port, serverSelectionTimeoutMS=10000) as client:
        try:
            assert client.admin.command("serverStatus")["pid"] == process.pid
            yield client.import_test
        finally:
            process.terminate()


def test_incremental_restore_and_replay(tmp_path, mongo):
    root, storage = tmp_path / "results", tmp_path / "storage"
    first, second, full = tmp_path / "v1", tmp_path / "v2", tmp_path / "full"
    make_results(root)
    runs, points = build(root, first, "3.4.0_DEV", limit=1)
    rid = next(iter(runs))
    trace = storage / next(iter(points.values()))["trace_file"]["path"]
    build(root, second, "3.5.0_DEV")
    build(root, full, "3.4.0_DEV")

    def load(package):
        loader.import_incremental(mongo, package, storage, dry_run=False)

    # Legacy exports kept build_info at the top level of manifest and had no checksum.
    manifest = json.loads((first / "manifest.json").read_text())
    del manifest["versions"]
    del manifest["datasets"][0]["build_info"]
    write_json(first / "manifest.json", manifest)
    point = json.loads((first / "perf_benchmarks.jsonl").read_text())
    del point["trace_file"]["sha256"]
    write_json(first / "perf_benchmarks.jsonl", point)
    host, port = mongo.client.address
    result = subprocess.run(
        [
            sys.executable, str(script), "import", "--dry-run",
            "--data-dir", str(first), "--traces-dir", str(storage),
            "--mongo-uri", f"mongodb://{host}:{port}", "--mongo-db", mongo.name,
        ],
        capture_output=True, text=True, check=True,
    )
    assert "new_runs=1" in result.stdout and "new_points=1" in result.stdout
    assert not mongo.list_collection_names() and not storage.exists()
    load(first)
    mongo.perf_runs.update_one({"run_id": rid}, {"$set": {"is_baseline": True}})
    snapshot = trace.read_bytes()
    load(second)
    # The same point under another benchmark ID must not bypass the compound unique key.
    duplicate = tmp_path / "duplicate"
    shutil.copytree(first, duplicate)
    previous = duplicate / "traces" / point["trace_file"]["path"]
    point["benchmark_id"] = "different-id"
    point["trace_file"]["path"] = f"{rid}/different-id.parquet"
    previous.rename(previous.with_name("different-id.parquet"))
    write_json(duplicate / "perf_benchmarks.jsonl", point)
    with pytest.raises(ValueError, match="已有工况 ID"):
        load(duplicate)
    assert not (storage / rid / "different-id.parquet").exists()
    load(full)
    load(first)
    load(second)
    assert trace.read_bytes() == snapshot
    assert len(list(storage.rglob("*.parquet"))) == 4
    assert mongo.perf_runs.count_documents({}) == 2
    assert mongo.perf_benchmarks.count_documents({}) == 4
    assert mongo.perf_runs.find_one({"run_id": rid})["is_baseline"]
    assert mongo.perf_runs.find_one({"run_id": rid})["finished_at"].minute == 21
    trace.unlink()
    load(first)
    assert trace.read_bytes() == snapshot
    trace.write_bytes(b"existing")
    with pytest.raises(ValueError, match="历史轨迹冲突"):
        load(first)
    assert trace.read_bytes() == b"existing"
    mongo.perf_runs.update_one({"run_id": rid}, {"$set": {"build_info.version": "other"}})
    with pytest.raises(ValueError, match="已有轮次"):
        load(first)


def test_repeat_matrix_version(tmp_path):
    root = tmp_path / "new-release"
    make_results(root, gateway=True)
    matrix = root / "matrix.tsv"
    rows = matrix.read_text().splitlines()
    matrix.write_text("\n".join(
        row + ("\tacg_version" if i == 0 else "\t3.5.1") for i, row in enumerate(rows)
    ))
    write_json(root / "metadata.json", {"build_info": {"deploy_mode": "cluster"}})
    runs, _ = build(root, tmp_path / "package")
    run = next(iter(runs.values()))
    assert run["build_info"]["version"] == "3.5.1"
    assert run["deploy_mode"] == "cluster"
