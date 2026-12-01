"""Cross-cutting rule: every route except the public ones needs login (R-SEC-01, R-SEC-02).

S2b: routes with path parameters are checked with a sample value. A parameter
name that is not mapped fails loudly.
"""

from app.config import PUBLIC_ENDPOINTS
from conftest import csrf_token

SAFE_METHODS = {"HEAD", "OPTIONS"}
PATH_VALUES = {"complaint_id": 1}


def concrete_path(rule) -> str:
    unknown = sorted(set(rule.arguments) - set(PATH_VALUES))
    assert not unknown, (
        f"{rule.rule} has path parameters {unknown} with no sample value: "
        "add them to PATH_VALUES in this test"
    )
    _, path = rule.build({n: PATH_VALUES[n] for n in rule.arguments}, append_unknown=False)
    return path


def test_every_route_rejects_anonymous_users_except_the_public_ones(app):
    client = app.test_client()
    token = csrf_token(client)  # a valid token, so only the login check can refuse
    checked = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint in PUBLIC_ENDPOINTS or rule.endpoint == "static":
            continue
        path = concrete_path(rule)
        for method in sorted(rule.methods - SAFE_METHODS):
            response = client.open(path, method=method, data={"csrf_token": token})
            assert response.status_code == 302, (method, rule.rule)
            assert "/login" in response.headers["Location"], (method, rule.rule)
            checked.append((method, rule.rule))
    assert ("GET", "/") in checked and ("POST", "/logout") in checked


def test_static_files_also_require_login(client):
    response = client.get("/static/anything.css")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_the_public_endpoints_are_exactly_login_and_health(app):
    public_rules = {
        rule.rule for rule in app.url_map.iter_rules() if rule.endpoint in PUBLIC_ENDPOINTS
    }
    assert public_rules == {"/login", "/health"}
