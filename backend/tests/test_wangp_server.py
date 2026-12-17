"""WanGPServer protocol with a fake runner script: no GPU, no WanGP install needed."""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pytest

from pn_studio.engines import local_wangp
from pn_studio.engines.local_wangp import WanGPConfig, WanGPServer

FAKE_RUNNER = textwrap.dedent(
    """
    import json, sys
    print("loading models...", flush=True)
    print("PNREADY", flush=True)
    for line in sys.stdin:
        path = line.strip()
        name = path.replace("\\\\", "/").rsplit("/", 1)[-1]
        if path == "quit":
            break
        if name.startswith("crash"):
            sys.exit(3)
        if name.startswith("hang"):
            import time; time.sleep(30)
        print("denoising step 1/3", flush=True)
        print("PNRESULT " + json.dumps({"success": True, "files": [path]}), flush=True)
    """
)


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> WanGPServer:
    runner = tmp_path / "fake_runner.py"
    runner.write_text(FAKE_RUNNER, encoding="utf-8")
    monkeypatch.setattr(local_wangp, "RUNNER", runner)
    monkeypatch.setattr(WanGPConfig, "python", property(lambda self: Path(sys.executable)))
    srv = WanGPServer(WanGPConfig(root=tmp_path, idle_shutdown_s=600), tmp_path / "work")
    yield srv
    srv.stop()


def test_server_reuses_one_process(server: WanGPServer, tmp_path: Path) -> None:
    r1, log1 = server.run(tmp_path / "job1.json", timeout_s=30)
    pid = server.proc.pid if server.proc else None
    r2, log2 = server.run(tmp_path / "job2.json", timeout_s=30)
    assert r1["success"] and r1["files"] == [str(tmp_path / "job1.json")]
    assert r2["files"] == [str(tmp_path / "job2.json")]
    assert server.proc is not None and server.proc.pid == pid  # models stayed loaded
    assert "denoising" in log2 and "loading models" not in log2  # log is per clip


def test_server_crash_and_restart(server: WanGPServer, tmp_path: Path) -> None:
    bad, _ = server.run(tmp_path / "crash.json", timeout_s=30)
    assert not bad["success"] and "stopped unexpectedly" in bad["errors"][0]
    good, _ = server.run(tmp_path / "job.json", timeout_s=30)  # fresh process
    assert good["success"]


def test_server_timeout_kills_process(server: WanGPServer, tmp_path: Path) -> None:
    with pytest.raises(TimeoutError):
        server.run(tmp_path / "hang.json", timeout_s=2)
    assert not server.alive()
