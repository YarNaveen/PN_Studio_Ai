"""Ask for the Supabase database password (hidden typing) and save DATABASE_URL into .env.

Run:  .\\.venv\\Scripts\\python scripts\\set_db_password.py
The password is URL-encoded (special characters are safe) and only stored in .env,
which git never commits.
"""

from __future__ import annotations

import getpass
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"

# From Supabase dashboard -> Connect -> Direct -> Session pooler (project hhospswzobkmlacvcvlz)
USER = "postgres.hhospswzobkmlacvcvlz"
HOST = "aws-1-eu-west-1.pooler.supabase.com"
PORT = 5432
DB = "postgres"


def main() -> int:
    if not ENV.exists():
        ENV.write_text(
            (ROOT / ".env.example").read_text(encoding="utf-8"), encoding="utf-8"
        )
    pw = getpass.getpass("Supabase database password (typing is hidden): ").strip()
    if not pw:
        print("No password entered - nothing changed.")
        return 1
    url = f"postgresql+psycopg://{USER}:{quote(pw, safe='')}@{HOST}:{PORT}/{DB}"
    text = ENV.read_text(encoding="utf-8")
    line = f"DATABASE_URL={url}"
    if re.search(r"^DATABASE_URL=.*$", text, flags=re.MULTILINE):
        text = re.sub(
            r"^DATABASE_URL=.*$", lambda _: line, text, count=1, flags=re.MULTILINE
        )
    else:
        text += f"\n{line}\n"
    ENV.write_text(text, encoding="utf-8")
    print("Saved DATABASE_URL in .env. Testing the connection...")

    import os
    import sys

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
