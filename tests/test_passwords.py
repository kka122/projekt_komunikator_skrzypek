import pytest

from app.security.passwords import hash_password, verify_password


def test_hash_verify_roundtrip():
    hashed = hash_password("correct horse")
    assert hashed != "correct horse"
    assert verify_password("correct horse", hashed)


def test_wrong_password_fails():
    hashed = hash_password("secret123")
    assert not verify_password("secret124", hashed)


def test_empty_password_rejected():
    with pytest.raises(ValueError):
        hash_password("")


def test_verify_handles_missing_hash():
    assert verify_password("anything", None) is False
    assert verify_password("", "x") is False
