import asyncio
import json

import httpx
import pytest

from app.server import ConfigError, create

ENV = {"FACET_URL": "http://facet.test", "FACET_API_KEY": "facet_secretkey"}


class Fake:
    def __init__(self, first_status=None):
        self.calls: list[httpx.Request] = []
        self.first_status = first_status

    def __call__(self, req):
        self.calls.append(req)
        if self.first_status and len(self.calls) == 1:
            return httpx.Response(self.first_status, headers={"retry-after": "0"})
        if req.method == "DELETE":
            return httpx.Response(204)
        if req.method in ("POST", "PATCH"):
            return httpx.Response(201 if req.method == "POST" else 200, json={"id": "abc123", **json.loads(req.content)})
        return httpx.Response(200, json={"data": [{"id": "abc123", "title": "Hello"}]})


def call(fake, name, **args):
    mcp = create(ENV, transport=httpx.MockTransport(fake))
    return asyncio.run(mcp.call_tool(name, args))


def payload(result):
    content = result[0] if isinstance(result, tuple) else result
    return json.loads(content[0].text)


def tool_names():
    return {t.name for t in asyncio.run(create(ENV).list_tools())}


@pytest.mark.parametrize("env", [{}, {"FACET_URL": "http://x", "FACET_API_KEY": "nope"},
                                 {"FACET_URL": "x", "FACET_API_KEY": "facet_x"}])
def test_bad_config_refused(env):
    with pytest.raises(ConfigError):
        create(env)


def test_tool_list():
    names = tool_names()
    for c in ("post", "project", "skill"):
        assert {f"create_{c}", f"update_{c}", f"delete_{c}"} <= names
    assert {"create_experience", "update_experience", "delete_experience", "list_experience",
            "list_posts", "get_profile", "update_profile"} <= names
    assert len(names) == 18


def test_create_post_defaults_to_draft():
    f = Fake()
    call(f, "create_post", fields={"title": "Hello", "content": "Body"})
    r = f.calls[0]
    assert r.headers["authorization"] == "Bearer facet_secretkey" and "facet_secretkey" not in str(r.url)
    assert json.loads(r.content) == {"title": "Hello", "content": "Body", "visibility": "public", "is_draft": True}


def test_skill_has_no_draft_field():
    f = Fake()
    call(f, "create_skill", fields={"name": "Playwright", "proficiency": "expert"})
    assert "is_draft" not in json.loads(f.calls[0].content)


def test_unknown_field_refused():
    f = Fake()
    with pytest.raises(Exception, match="can't set"):
        call(f, "update_experience", record_id="abc123", fields={"owner": "x"})
    assert not f.calls


def test_delete_needs_confirm_and_valid_id():
    f = Fake()
    with pytest.raises(Exception, match="confirm=true"):
        call(f, "delete_project", record_id="abc123")
    with pytest.raises(Exception, match="record_id"):
        call(f, "delete_project", record_id="../profile", confirm=True)
    assert not f.calls
    call(f, "delete_project", record_id="abc123", confirm=True)
    assert f.calls[0].method == "DELETE" and f.calls[0].url.path == "/api/v1/projects/abc123"


def test_rate_limit_retried():
    f = Fake(first_status=429)
    out = payload(call(f, "list_posts"))
    assert len(f.calls) == 2 and out["data"][0]["id"] == "abc123"


def test_scope_error_explained():
    with pytest.raises(Exception, match="scope"):
        call(lambda r: httpx.Response(403), "get_profile")
