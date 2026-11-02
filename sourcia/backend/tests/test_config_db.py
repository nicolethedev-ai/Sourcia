import pytest

from app.config import LOCAL_DATABASE_URL, build_database_url


def test_local_default():
    assert build_database_url({}) == LOCAL_DATABASE_URL


def test_database_url_env_is_used_locally():
    assert build_database_url({"DATABASE_URL": "postgresql://x/y"}) == "postgresql://x/y"


def test_cloud_url_quotes_special_characters_and_requires_ssl():
    url = build_database_url({"DB_HOST": "h.example", "DB_USER": "u",
                              "DB_PASSWORD": "p@ss/w:rd!", "DB_NAME": "sourcia"})
    assert url == "postgresql://u:p%40ss%2Fw%3Ard%21@h.example:5432/sourcia?sslmode=require"


def test_cloud_requires_credentials_when_host_is_set():
    with pytest.raises(RuntimeError, match="DB_USER"):
        build_database_url({"DB_HOST": "h.example"})