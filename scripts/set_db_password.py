"""Connect PN Studio AI to a Supabase project: saves DATABASE_URL into .env and tests it.

Run:  .\\.venv\\Scripts\\python scripts\\set_db_password.py
It asks for:
  1. the "Session pooler" connection string from Supabase (Connect button -> Direct ->
     Session pooler). It contains [YOUR-PASSWORD] as a placeholder, which is fine.
  2. your database password (typing is hidden).
The password is URL-encoded (special characters are safe) and only stored in .env,
which git never commits.
"""

from __future__ import annotations

import getpass
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"

# Current project (naveenymsd account, West EU) — press Enter at the first prompt to use it.
DEFAULT_POOLER = (
    "postgresql://postgres.cqkijgbfvoomnwhebhdq:[YOUR-PASSWORD]"
    "@aws-1-eu-west-1.pooler.supabase.com:5432/postgres"
)


def set_env_value(text: str, key: str, value: str) -> str:
    """Replace KEY=... in .env text, or append it."""
    line = f"{key}={value}"
    pattern = rf"^{re.escape(key)}=.*$"
    if re.search(pattern, text, flags=re.MULTILINE):
        return re.sub(pattern, lambda _: line, text, count=1, flags=re.MULTILINE)
    return text.rstrip("\n") + f"\n{line}\n"


def main() -> int:
    if not ENV.exists():
        ENV.write_text(
            (ROOT / ".env.example").read_text(encoding="utf-8"), encoding="utf-8"
        )

    raw = (
        input(
            "Paste the Session pooler connection string (or press Enter for the default project): "
        )
        .strip()
        .strip('"')
        or DEFAULT_POOLER
    )
    # postgresql://USER:ANYTHING@HOST:PORT/DB  (the password part may be [YOUR-PASSWORD])
    m = re.match(
        r"^postgres(?:ql)?(?:\+psycopg)?://([^:@/]+)(?::[^@]*)?@([^:/]+)(?::(\d+))?(?:/([^?]*))?",
        raw,
    )
    if not m:
        print(
            "That doesn't look like a postgresql://... connection string. Nothing changed."
        )
        return 1
    user, host = m.group(1), m.group(2)
    port = int(m.group(3) or 5432)
    db = m.group(4) or "postgres"
    if "pooler.supabase.com" not in host:
        print(
            "Warning: this is not a pooler address. Use 'Session pooler' (works on IPv4)."
        )

    pw = getpass.getpass("Database password (typing is hidden): ").strip()
    if not pw:
        print("No password entered - nothing changed.")
        return 1

    url = f"postgresql+psycopg://{user}:{quote(pw, safe='')}@{host}:{port}/{db}"
    text = ENV.read_text(encoding="utf-8")
    text = set_env_value(text, "DATABASE_URL", url)
    # Project ref is the part after "postgres." in the pooler user name.
    if user.startswith("postgres."):
        text = set_env_value(
            text, "SUPABASE_URL", f"https://{user.split('.', 1)[1]}.supabase.co"
        )
    ENV.write_text(text, encoding="utf-8")
    print("Saved to .env. Testing the connection...")

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ["DATABASE_URL"] = url
    from pn_studio.db.session import check_db, make_engine

    ok, err = check_db(make_engine(url))
    if ok:
        print("SUCCESS: connected to Supabase.")
        return 0
    print(f"FAILED to connect ({err}). Check the password, or reset it in Supabase:")
    print(
        "  Project Settings -> Database -> Reset database password, then run this again."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
