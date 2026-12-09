"""Unit tests for the Postgres load script (no database needed)."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "load_serving_db", Path(__file__).parent.parent / "scripts" / "load_serving_db.py")
load = importlib.util.module_from_spec(spec)
spec.loader.exec_module(load)


def test_special_characters_in_password_are_encoded():
    url = "postgresql://postgres.abc:p@ss#1/x@aws-0-us-west-2.pooler.supabase.com:5432/postgres"
    assert load.encode_password(url) == (
        "postgresql://postgres.abc:p%40ss%231%2Fx@aws-0-us-west-2.pooler.supabase.com:5432/postgres")


def test_plain_and_already_encoded_passwords_are_unchanged():
    for url in ["postgresql://u:plain123@host:5432/db", "postgresql://u:a%40b@host:5432/db"]:
        assert load.encode_password(url) == url
