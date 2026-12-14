import os
import statistics
import time

import jwt

from .utils import MwdbTest, ShouldRaise, admin_login, rand_string


def test_profile_change_invalidate(typical_session, admin_session):
    typical_login = typical_session.userinfo["login"]
    typical_session.add_sample()

    # "Typical" shouldn't be able to create api key for admin
    with ShouldRaise(status_code=403):
        typical_session.api_key_create(admin_login(), "test key")
    api_key = typical_session.api_key_create(typical_login, "test key").json()

    typical_via_api = MwdbTest()
    typical_via_api.set_auth_token(api_key["token"])

    # All sessions OK
    typical_session.recent_samples(1)
    typical_via_api.recent_samples(1)

    admin_session.request("PUT", "/user/" + typical_login, json={"disabled": True})

    # Password-based session: invalidated, APIKey-based session: forbidden
    with ShouldRaise(status_code=403):
        typical_via_api.recent_samples(1)
    with ShouldRaise(status_code=401):
        typical_session.recent_samples(1)

    admin_session.request("PUT", "/user/" + typical_login, json={"disabled": False})

    # Password-based session: need to reauth, APIKey-based session: Ok
    typical_via_api.recent_samples(1)
    with ShouldRaise(status_code=401):
        typical_session.recent_samples(1)

    typical_session.login_as(typical_login, typical_login)
    typical_session.recent_samples(1)


def test_profile_password_change(typical_session, admin_session):
    typical_login = typical_session.userinfo["login"]
    typical_session.add_sample()

    set_pass_token = admin_session.request(
        "GET", f"/user/{typical_login}/change_password"
    )["token"]

    # Shouldn't be able to use as session token
    typical_session.set_auth_token(set_pass_token)
    with ShouldRaise(status_code=401):
        typical_session.recent_samples(1)

    typical_session.request(
        "POST",
        "/auth/change_password",
        json={"password": "very_new_password", "token": set_pass_token},
    )

    typical_session.login_as(typical_login, "very_new_password")

    # Valid only once
    with ShouldRaise(status_code=403):
        typical_session.request(
            "POST",
            "/auth/change_password",
            json={"password": typical_login, "token": set_pass_token},
        )

    set_pass_token = admin_session.request(
        "GET", f"/user/{typical_login}/change_password"
    )["token"]
    typical_session.request(
        "POST",
        "/auth/change_password",
        json={"password": typical_login, "token": set_pass_token},
    )
    typical_session.login_as(typical_login, typical_login)
    typical_session.recent_samples(1)


def test_api_key_management(typical_session, admin_session):
    typical = typical_session.clone_session()
    typical_login = typical_session.userinfo["login"]
    admin_key = admin_session.api_key_create(admin_login(), "admin key").json()
    typical_key = admin_session.api_key_create(typical_login, "typical key 1").json()
    typical_key_2 = admin_session.api_key_create(typical_login, "typical key 2").json()

    # New keys are issued without "Allow management API" scope by default
    assert admin_key["management_enabled"] is False
    assert typical_key["management_enabled"] is False

    # It should be possible to create API key without sending any payload
    # Should fall back to empty name and non-management scope
    res = admin_session.session.post(
        admin_session.mwdb_url + f"/user/{typical_login}/api_key"
    )
    res.raise_for_status()
    assert res.json()["name"] == ""
    assert res.json()["management_enabled"] is False

    typical.set_auth_token(typical_key["token"])
    typical.add_sample()

    # Deleting API keys using API key authentication is disallowed,
    # including own keys
    with ShouldRaise(status_code=403):
        typical.api_key_delete(admin_key["id"])
    with ShouldRaise(status_code=403):
        typical.api_key_delete(typical_key["id"])

    # Typical user can't delete other user's key using interactive session
    with ShouldRaise(status_code=404):
        typical_session.api_key_delete(admin_key["id"])
    # Own key can be deleted using interactive session
    typical_session.api_key_delete(typical_key["id"])

    with ShouldRaise(status_code=401):
        typical.add_sample()

    typical.set_auth_token(typical_key_2["token"])
    typical.add_sample()

    admin_session.api_key_delete(admin_key["id"])
    admin_session.api_key_delete(typical_key_2["id"])

    with ShouldRaise(status_code=401):
        typical.add_sample()


def test_api_key_limited_scope(typical_session, admin_session):
    typical_login = typical_session.userinfo["login"]

    # Typical user can issue own management key with manage_profile capability
    typical_regular_key = typical_session.api_key_create(
        typical_login, "regular key"
    ).json()
    typical_management_key = typical_session.api_key_create(
        typical_login, "management key", management_enabled=True
    ).json()
    admin_management_key = admin_session.api_key_create(
        admin_login(), "admin key", management_enabled=True
    ).json()
    assert typical_regular_key["management_enabled"] is False
    assert typical_management_key["management_enabled"] is True
    assert admin_management_key["management_enabled"] is True

    typical_regular = MwdbTest()
    typical_regular.set_auth_token(typical_regular_key["token"])
    typical_management = MwdbTest()
    typical_management.set_auth_token(typical_management_key["token"])
    admin_management = MwdbTest()
    admin_management.set_auth_token(admin_management_key["token"])

    # Data-plane endpoints are available for all API keys
    typical_regular.recent_samples(1)
    typical_management.recent_samples(1)

    # Endpoints without allow_api_key marker are strictly disallowed:
    # token refresh is available only for interactive sessions
    for key_session in (typical_regular, admin_management):
        with ShouldRaise(status_code=403):
            key_session.request("POST", "/auth/refresh")

    # Issuing API keys using API key authentication is disallowed as well,
    # even for keys with management scope
    with ShouldRaise(status_code=403):
        typical_regular.request(
            "POST", f"/user/{typical_login}/api_key", json={"name": "nested key"}
        )
    with ShouldRaise(status_code=403):
        admin_management.request(
            "POST", f"/user/{admin_login()}/api_key", json={"name": "nested key"}
        )

    # Management endpoints are available only for keys with management scope
    with ShouldRaise(status_code=403):
        typical_regular.request("GET", "/server/admin")
    # Management scope is not enough on its own: capabilities are still
    # required, so typical user can't get extended server information
    with ShouldRaise(status_code=403):
        typical_management.request("GET", "/server/admin")
    # Admin's key combines management scope with manage_users capability
    admin_management.request("GET", "/server/admin")

    typical_session.api_key_delete(typical_regular_key["id"])
    typical_session.api_key_delete(typical_management_key["id"])
    admin_session.api_key_delete(admin_management_key["id"])


def test_jwt_legacy_api_keys(admin_session):
    secret_key = "e2e-testing-key"
    api_key_id = admin_session.api_key_create("admin", "testing-key").json()["id"]

    pre2_7_payload = {"login": "admin", "api_key_id": api_key_id}

    pre2_7_token = jwt.encode(pre2_7_payload, secret_key, algorithm="HS512")

    session = MwdbTest()
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    session.set_auth_token(pre2_7_token)
    response = session.request("get", "/server")
    assert response["is_authenticated"]


def test_invalid_jwt(admin_session):
    secret_key = "e2e-testing-key"
    correct_claims = jwt.decode(
        admin_session.auth_token, options={"verify_signature": False}
    )

    session = MwdbTest()

    # Test if JWT is correctly validated
    incorrect_audience = {**correct_claims, "aud": "http://evil.com"}
    session.set_auth_token(
        jwt.encode(incorrect_audience, secret_key, algorithm="HS512")
    )
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    expired_jwt = {**correct_claims, "exp": correct_claims["iat"]}
    session.set_auth_token(jwt.encode(expired_jwt, secret_key, algorithm="HS512"))
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    wrong_scope_jwt = {**correct_claims, "scope": "420_no_scope"}
    session.set_auth_token(jwt.encode(wrong_scope_jwt, secret_key, algorithm="HS512"))
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    # Test missing fields to check if old token doesn't cause ISE 500
    only_login_jwt = {"login": "admin"}
    session.set_auth_token(jwt.encode(only_login_jwt, secret_key, algorithm="HS512"))
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    missing_scope_jwt = {**correct_claims}
    del missing_scope_jwt["scope"]
    session.set_auth_token(jwt.encode(missing_scope_jwt, secret_key, algorithm="HS512"))
    response = session.request("get", "/server")
    assert not response["is_authenticated"]

    missing_sub_jwt = {**correct_claims}
    del missing_sub_jwt["sub"]
    session.set_auth_token(jwt.encode(missing_sub_jwt, secret_key, algorithm="HS512"))
    response = session.request("get", "/server")
    assert not response["is_authenticated"]


def test_auth_too_long_password():
    api = MwdbTest()
    with ShouldRaise(status_code=400):
        api.login_as(admin_login(), "a" * 80)


def test_auth_login_validation():
    api = MwdbTest()
    with ShouldRaise(status_code=400):
        api.login_as(admin_login() + "\n", os.environ["MWDB_ADMIN_PASSWORD"])
    with ShouldRaise(status_code=400):
        api.login_as(admin_login() + "\r", os.environ["MWDB_ADMIN_PASSWORD"])


def test_auth_login_not_leaking_user_existence_by_timing():
    api = MwdbTest()

    def attempt(login, password):
        start = time.perf_counter()
        res = api.session.post(
            api.mwdb_url + "/auth/login",
            json={"login": login, "password": password},
        )
        elapsed = time.perf_counter() - start
        assert res.status_code == 403
        return elapsed

    # Warm-up request to skip one-off connection setup costs
    attempt(admin_login(), rand_string())

    # Both failures should cost exactly one bcrypt check, so a login
    # attempt for a non-existent user must not be noticeably faster than
    # one with a wrong password for an existing user.
    wrong_password = statistics.median(
        [attempt(admin_login(), rand_string()) for _ in range(3)]
    )
    nonexistent_user = statistics.median(
        [attempt("no_such_" + rand_string(), rand_string()) for _ in range(3)]
    )
    # Generous margin: without the fix the ratio is close to 0,
    # with the fix both times are roughly equal
    assert nonexistent_user >= 0.5 * wrong_password


def test_register_login_validation(admin_session):
    with ShouldRaise(status_code=400):
        admin_session.request(
            "POST",
            "/user/" + rand_string() + "\n",
            json={"email": "test@test.pl", "additional_info": "Test user"},
        )
    with ShouldRaise(status_code=400):
        admin_session.request(
            "POST",
            "/user/private\n",
            json={"email": "test@test.pl", "additional_info": "Test user"},
        )
    with ShouldRaise(status_code=400):
        admin_session.request(
            "POST",
            "/user/" + "a" * 32 + "\n",
            json={"email": "test@test.pl", "additional_info": "Test user"},
        )


def test_group_name_validation(admin_session):
    with ShouldRaise(status_code=400):
        admin_session.create_group(rand_string() + "\n")
    with ShouldRaise(status_code=400):
        admin_session.create_group("private")
    admin_session.create_group("valid_group_name")
    with ShouldRaise(status_code=400):
        admin_session.set_group("valid_group_name", new_name=rand_string() + "\n")
    with ShouldRaise(status_code=400):
        admin_session.set_group("valid_group_name", new_name="private")
    admin_session.set_group("valid_group_name", new_name="valid_group_name_2")
    admin_session.remove_group("valid_group_name_2")


def test_session_token_lifetime(typical_session):
    # Lifetime is set by the session_timeout option (24 hours by default)
    expected_lifetime = int(os.environ.get("MWDB_SESSION_TIMEOUT", 24 * 3600))

    def token_lifetime(token):
        claims = jwt.decode(token, options={"verify_signature": False})
        return claims["exp"] - claims["iat"]

    session = MwdbTest()
    login = typical_session.userinfo["login"]
    token = session.login_as(login, login)["token"]
    assert token_lifetime(token) == expected_lifetime

    # Refreshed session tokens have the same lifetime
    refreshed_token = session.request("POST", "/auth/refresh")["token"]
    assert token_lifetime(refreshed_token) == expected_lifetime
