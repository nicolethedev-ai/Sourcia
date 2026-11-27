from datetime import datetime, timezone

from scripts.check_domain import cert_covers, days_until, host_matches, missing_headers


def test_days_until():
    now = datetime(2029, 12, 1, tzinfo=timezone.utc)
    assert days_until("Jan  1 00:00:00 2030 GMT", now) == 31


def test_missing_headers_is_case_insensitive():
    full = {"Content-Security-Policy": "x", "Strict-Transport-Security": "x",
            "X-Frame-Options": "x", "X-Content-Type-Options": "x", "Referrer-Policy": "x"}
    assert missing_headers(full) == []
    assert missing_headers({"content-security-policy": "x"}) == [
        "strict-transport-security", "x-frame-options", "x-content-type-options", "referrer-policy"]


def test_host_matching_rules():
    assert host_matches("sourcia.nicolethedev.top", "SOURCIA.nicolethedev.top")
    assert host_matches("*.nicolethedev.top", "a.nicolethedev.top")
    assert not host_matches("*.nicolethedev.top", "a.b.nicolethedev.top")
    assert not host_matches("*.nicolethedev.top", "nicolethedev.top")


def test_cert_covers_uses_san_entries():
    cert = {"subjectAltName": (("DNS", "sourcia.nicolethedev.top"),
                               ("DNS", "*.sourcia.nicolethedev.top"))}
    assert cert_covers(cert, "sourcia.nicolethedev.top")
    assert cert_covers(cert, "api-origin.sourcia.nicolethedev.top")
    assert not cert_covers(cert, "evil.example.com")