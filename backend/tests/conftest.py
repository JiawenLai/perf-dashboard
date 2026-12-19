"""Ephemeral MongoDB instance for tests that perform writes."""

import os
import shutil
import socket
import subprocess

import pytest
from pymongo import MongoClient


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
    with (
        subprocess.Popen(
            [
                executable,
                "--dbpath",
                str(dbpath),
                "--port",
                str(port),
                "--bind_ip",
                "127.0.0.1",
                "--nounixsocket",
                "--logpath",
                str(tmp_path / "mongod.log"),
            ]
        ) as process,
        MongoClient("127.0.0.1", port, serverSelectionTimeoutMS=10000) as client,
    ):
        try:
            assert client.admin.command("serverStatus")["pid"] == process.pid
            yield client.import_test
        finally:
            process.terminate()
