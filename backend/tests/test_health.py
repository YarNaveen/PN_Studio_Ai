from fastapi.testclient import TestClient

from pn_studio.api.v1 import health as health_module
from pn_studio.main import create_app
from pn_studio.services.gpu import GpuInfo


def test_health_ok_without_gpu(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "get_gpu_info", lambda: None)
    client = TestClient(create_app())
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["app"] == "PN Studio AI"
    assert body["db"] == {"ok": True, "kind": "sqlite", "error": None}
    assert body["gpu"] is None


def test_health_reports_gpu(monkeypatch) -> None:
    fake = GpuInfo(name="Fake GPU", vram_total_mb=6144, vram_free_mb=5000, driver="1.0")
    monkeypatch.setattr(health_module, "get_gpu_info", lambda: fake)
    r = TestClient(create_app()).get("/api/v1/health")
    assert r.json()["gpu"]["vram_total_mb"] == 6144
