"""Shared test setup. Tests never touch Supabase or the GPU."""

import os

# Force a throwaway local SQLite DB and ignore the developer's .env DATABASE_URL.
os.environ["DATABASE_URL"] = ""
