from pn_studio.core.config import Secrets, load_settings
from pn_studio.core.paths import PROJECT_ROOT
from pn_studio.db.session import db_kind


def test_sqlite_fallback_when_no_database_url() -> None:
    s = load_settings(secrets=Secrets(database_url=""))
    assert s.database_url.startswith("sqlite:///")
    assert db_kind(s.database_url) == "sqlite"


def test_supabase_url_used_when_set() -> None:
    url = "postgresql+psycopg://user:pw@example.pooler.supabase.com:5432/postgres"
    s = load_settings(secrets=Secrets(database_url=url))
    assert s.database_url == url
    assert db_kind(url) == "postgres"


def test_paths_are_inside_project() -> None:
    s = load_settings(secrets=Secrets())
    assert s.path("logs") == PROJECT_ROOT / "data" / "logs"


def test_one_gpu_job_at_a_time() -> None:
    s = load_settings(secrets=Secrets())
    assert s.raw["gpu"]["max_concurrent_jobs"] == 1
