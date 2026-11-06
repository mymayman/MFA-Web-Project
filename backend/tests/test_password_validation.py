"""Password boundary and Unicode regression tests; fixtures are synthetic."""
import unicodedata

import pytest

from app.db import get_db
from conftest import login, register


@pytest.mark.parametrize("password, expected", [
    pytest.param("A1!" + "p" * 3, 400, id="ascii-6"),
    pytest.param("A1!" + "p" * 4, 201, id="ascii-7"),
    pytest.param("A1!" + "p" * 11, 201, id="ascii-14"),
    pytest.param("A1!" + "p" * 12, 201, id="ascii-15"),
    pytest.param("A1!" + "p" * 125, 201, id="ascii-128"),
    pytest.param("A1!" + "p" * 126, 400, id="ascii-129"),
    pytest.param("Đ1!" + "ậ" * 4, 201, id="vietnamese-7"),
    pytest.param("Đ1!" + "ậ" * 125, 201, id="vietnamese-128"),
    pytest.param("A1!" + "🔒" * 3, 400, id="astral-6"),
    pytest.param("A1!" + "🔒" * 4, 201, id="astral-7"),
    pytest.param("A1!" + "🔒" * 125, 201, id="astral-128"),
    pytest.param("A1!" + "🔒" * 126, 400, id="astral-129"),
    pytest.param("A1!pppp" + "\x00", 400, id="nul"),
    pytest.param("A1!pppp" + "\ud800", 400, id="unpaired-high-surrogate"),
    pytest.param("A1!pppp" + "\udfff", 400, id="unpaired-low-surrogate"),
])
def test_registration_password_boundaries_and_unicode(app, client, caplog, password, expected):
    response = register(client, password=password)
    assert response.status_code == expected
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == (1 if expected == 201 else 0)
    if expected == 201:
        assert login(client, password=password).status_code == 200
    else:
        assert response.json["message"] == "Mật khẩu phải có từ 7 đến 128 ký tự và không chứa ký tự NUL."
    # Neither errors nor application logs should echo the submitted password.
    assert not (password in response.get_data(as_text=True))
    assert not (password in caplog.text)


def test_password_unicode_is_not_normalized_or_silently_truncated(client):
    password = "Ma\u0323\u0302t-kha\u0302\u0309u-🔒1"
    assert register(client, password=password).status_code == 201
    assert login(client, password=unicodedata.normalize("NFC", password)).status_code == 401
    assert login(client, password=password).status_code == 200
    assert login(client, password=password[:-1]).status_code == 401


@pytest.mark.parametrize("password", [
    pytest.param("abc123!", id="missing-uppercase"),
    pytest.param("Abcdef!", id="missing-digit"),
    pytest.param("Abcd123", id="missing-special"),
    pytest.param("Abc123 ", id="space-is-not-special"),
    pytest.param("1234567", id="numeric-only"),
    pytest.param("abcdefg", id="lowercase-only"),
])
def test_registration_requires_uppercase_digit_and_special(client, password):
    response = register(client, password=password)
    assert response.status_code == 400
    assert response.json["message"] == "Mật khẩu phải có chữ hoa, chữ số (0–9) và ký tự đặc biệt."
