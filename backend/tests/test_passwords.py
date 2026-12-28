from backend.app.security.passwords import hash_password, verify_password


def test_password_is_not_stored_as_plain_text():
    password_hash = hash_password("example-password-123")

    assert "example-password-123" not in password_hash
    assert password_hash.startswith("$argon2id$")


def test_correct_password_is_accepted_and_wrong_one_rejected():
    password_hash = hash_password("example-password-123")

    assert verify_password("example-password-123", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_same_password_gets_different_hashes():
    assert hash_password("example-password-123") != hash_password("example-password-123")


def test_invalid_hash_is_rejected():
    assert not verify_password("example-password-123", "not-a-real-hash")