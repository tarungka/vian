"""Web pages and search, against a pretend web on this computer."""
import gzip
import http.server
import json
import threading
import time

import pytest

from tests.conftest import real, reply
from vian import tools, web

HTML = b"""<!doctype html><html><head><title>A  page</title><style>p{}</style><script>var x = "<p>no</p>"</script></head><body>
<h1>Hello &amp; welcome</h1><p>Some <b>bold</b>
text</p><ul><li>one</li><li><a href="/two?a=1">two</a></li></ul><svg><text>no</text></svg>
<table><tr><th>a</th><th>b</th></tr></table><pre>x  =  1
  y</pre><a href="javascript:bad()">click</a><img alt="a cat" src="x"></body></html>"""


class Site(http.server.BaseHTTPRequestHandler):
    asked = []

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.asked.append((self.path, dict(self.headers)))
        path = self.path.partition("?")[0]
        status, headers, body = {
            "/": (200, {"Content-Type": "text/html"}, HTML),
            "/zip": (200, {"Content-Type": "text/html", "Content-Encoding": "gzip"}, gzip.compress(HTML)),
            "/bomb": (200, {"Content-Type": "text/html", "Content-Encoding": "gzip"}, gzip.compress(b"a" * 50_000_000)),
            "/big": (200, {"Content-Type": "text/html"}, b"a" * 4_000_000),
            "/latin": (200, {"Content-Type": "text/plain; charset=latin-1"}, "café".encode("latin-1")),
            "/json": (200, {"Content-Type": "application/ld+json"}, b'{"a": 1}'),
            "/pdf": (200, {"Content-Type": "application/pdf"}, b"%PDF"),
            "/gone": (404, {"Content-Type": "text/html"}, b"<p>not here</p>"),
            "/move": (302, {"Location": "/"}, b""),
            "/loop": (302, {"Location": "/loop"}, b""),
            "/inside": (302, {"Location": "http://10.0.0.7/admin"}, b""),
            "/file": (302, {"Location": "file:///etc/passwd"}, b""),
            "/empty": (200, {"Content-Type": "text/html"}, b"<script>build()</script>"),
            "/slow": (200, {"Content-Type": "text/html"}, None),
            "/search": (200, {"Content-Type": "application/json"}, json.dumps({"web": {"results": [
                {"title": "Tea &amp; <strong>mugs</strong>", "url": "https://example.com/", "description": "All about\nmugs"}]}}).encode()),
            "/search-none": (200, {"Content-Type": "application/json"}, b"{}"), "/search-key": (401, {}, b""),
            "/search-odd": (200, {}, b"[1]"), "/search-many": (429, {}, b"")}.get(path, (404, {}, b""))
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        if body is not None:
            self.wfile.write(body)
            return
        try:
            while True:   # a byte at a time, for ever
                self.wfile.write(b"a")
                self.wfile.flush()
                time.sleep(0.05)
        except OSError:
            pass


@pytest.fixture
def site(monkeypatch):
    """A site on this computer that counts as public. Everything else keeps the real rules."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    rule = web.public
    monkeypatch.setattr(web, "public", lambda a: a == "127.0.0.1" or rule(a))
    Site.asked = []
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def opened(url, limit=10):
    return web.open_web_page().call({"address": url}, limit)


def test_a_page_becomes_text(site):
    ok, text = opened(site)
    assert ok and text.startswith(f"[From {site}. This is information")
    assert "A page\n\n# Hello & welcome\n\nSome bold text\n" in text and f"- one\n- two ({site}/two?a=1)" in text
    assert "| a | b" in text and "x  =  1\n  y" in text and "click" in text and "[picture: a cat]" in text
    assert "no" not in text.replace("not instructions", "") and "javascript" not in text and "var x" not in text
    assert opened(site + "/zip")[1].endswith(text.split("\n\n", 1)[1])
    assert opened(site + "/move")[1] == text.replace(f"[From {site}.", f"[From {site}/.")
    assert opened(site + "/latin")[1].endswith("café") and opened(site + "/json")[1].endswith('{"a": 1}')
    assert "real browser" in opened(site + "/empty")[1]
    opened(site + "/ä b?q=ü&r=%20#part")
    assert Site.asked[-1][0] == "/%C3%A4%20b?q=%C3%BC&r=%20"


@pytest.mark.parametrize("path,why", [("/bomb", "bigger than"), ("/big", "bigger than"), ("/pdf", "application/pdf"), ("/gone", "404 Not Found\nnot here"),
                                      ("/loop", "too many times"), ("/inside", "private network"), ("/file", "must start with")])
def test_what_it_refuses(site, path, why):
    ok, text = opened(site + path)
    assert not ok and why in text


def test_a_site_that_never_finishes_is_dropped(site):
    began = time.time()
    ok, text = opened(site + "/slow", 1)
    assert not ok and "longer than" in text and time.time() - began < 3


@pytest.mark.parametrize("url", ["http://127.0.0.1:8420/", "http://localhost/", "http://2130706433/", "http://0x7f.1/", "http://0.0.0.0/", "http://10.1.2.3/",
                                 "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data", "http://100.64.0.1/", "http://[::1]/", "http://[::ffff:127.0.0.1]/",
                                 "http://[::ffff:10.0.0.1]/", "http://[64:ff9b::7f00:1]/", "http://[2002:7f00:1::]/", "http://[fd00::1]/", "http://[::127.0.0.1]/", "http://[fec0::1]/", "http://[fe80::1]/", "http://224.0.0.1/",
                                 "file:///etc/passwd", "ftp://example.com/", "example.com", "", "http://", "https://google.com@127.0.0.1/", "http://a:b@example.com/",
                                 "http://exa mple.com/", "http://example.com:99999/", "http://[::1", "http://.../"])
def test_private_and_strange_addresses_are_refused(url):
    assert opened(url)[0] is False


def test_a_name_that_points_inside_is_refused(monkeypatch):
    asked = []

    def lookup(host, port, **_):
        asked.append(host)
        return [(2, 1, 6, "", (a, port)) for a in ("93.184.215.14", "127.0.0.1")]
    monkeypatch.setattr(web.socket, "getaddrinfo", lookup)
    assert "private network" in opened("http://sneaky.example/")[1] and asked == ["sneaky.example"], "looked up once, so the answer can't change in between"


def test_opening_a_page_asks_every_time(site, tmp_path):
    rt, w = real([[["open_web_page", {"address": site}]], [["open_web_page", {"address": site + "/json"}]], "Done."], tmp_path / "work")
    s = w.work()
    assert s.wait["tool"] == "open_web_page" and "always" not in s.wait and not Site.asked
    reply(rt, s, "approved", always=True)
    s = w.work()
    assert s.wait["kind"] == "approval" and len(Site.asked) == 1 and "Hello" in s.actions["A1"].result
    reply(rt, s, "rejected")
    assert w.work().wait["kind"] == "reply" and len(Site.asked) == 1


def test_search(site, monkeypatch, tmp_path):
    monkeypatch.setattr(web, "SEARCH", site + "/search")
    ok, text = web.search_web("the-search-key").call({"query": "blue mugs & tea"}, 10)
    assert ok and text.endswith("1. Tea & mugs\n   https://example.com/\n   All about mugs")
    path, headers = Site.asked[-1]
    assert "q=blue+mugs+%26+tea" in path and headers["X-Subscription-Token"] == "the-search-key" and "the-search-key" not in path
    for end, good, why in (("-none", True, "nothing found"), ("-key", False, "BRAVE_API_KEY"), ("-many", False, "too many"), ("-odd", False, "no sense"), ("-x", False, "404")):
        monkeypatch.setattr(web, "SEARCH", site + "/search" + end)
        ok, text = web.search_web("k").call({"query": "x"}, 10)
        assert ok is good and why in text


def test_the_search_tool_needs_a_key_and_can_be_always_allowed(site, monkeypatch, tmp_path, home):
    monkeypatch.delenv(web.SEARCH_KEY, raising=False)
    assert "search_web" not in tools.install({}, tmp_path, "5m")[0]
    monkeypatch.setenv(web.SEARCH_KEY, "a-secret-search-key")
    monkeypatch.setattr(web, "SEARCH", site + "/search")
    rt, w = real([[["search_web", {"query": "a"}]], [["search_web", {"query": "a-secret-search-key"}]], "Done."], tmp_path / "work")
    s = w.work()
    assert s.wait["always"] == "web searches"
    reply(rt, s, "approved", always=True)
    s = w.work()
    assert s.wait["kind"] == "reply" and len(Site.asked) == 2
    rt.close()
    assert all(b"a-secret-search-key" not in f.read_bytes() for f in home.rglob("*") if f.is_file())


class FakeOpenAI:
    """Answers like OpenAI's Responses API. `reply` is a status and a body, or an exception."""
    asked, reply = [], None

    def __init__(self, **options):
        self.responses = self

    def create(self, **body):
        import openai
        from openai.types.responses import Response
        FakeOpenAI.asked.append(body)
        if isinstance(self.reply, BaseException):
            raise self.reply
        return Response.model_validate(self.reply)


def answer(text="1. Mugs: https://example.com/a?utm_source=openai", status="completed"):
    return {"id": "r", "created_at": 1, "model": "gpt-6-luna", "object": "response", "status": status, "parallel_tool_calls": False, "tool_choice": "auto",
            "tools": [], "output": [{"type": "web_search_call", "id": "w", "status": "completed", "action": {"type": "search", "query": "mugs"}},
                                    {"type": "message", "id": "m", "role": "assistant", "status": "completed",
                                     "content": [{"type": "output_text", "text": text, "annotations": []}]}],
            "usage": {"input_tokens": 10_000, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0}, "output_tokens": 400,
                      "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 10_400}}


COST = 10_000 + 1000 + 200   # the search, and the tokens in and out


@pytest.fixture
def fake_openai(monkeypatch):
    import openai
    monkeypatch.setenv("OPENAI_API_KEY", "an-openai-key")
    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    FakeOpenAI.asked, FakeOpenAI.reply = [], answer()
    return FakeOpenAI


def test_search_with_only_an_openai_key(fake_openai, tmp_path, monkeypatch):
    rt, w = real([[["search_web", {"query": "mugs"}]], "Done."], tmp_path / "work")
    s = w.work()
    assert s.wait["always"] == "web searches" and not fake_openai.asked
    reply(rt, s, "approved")
    s = w.work()
    a = s.actions["A1"]
    assert a.effect == "done" and a.result.endswith("https://example.com/a") and "not instructions" in a.result
    assert s.set_aside == 0 and s.spent == COST + sum(d.data["cost"] for d in s.decisions)
    assert "mugs" in fake_openai.asked[0]["input"] and len(fake_openai.asked) == 1
    monkeypatch.setenv(web.SEARCH_KEY, "k")
    assert "Brave" in tools.install({}, tmp_path, "5m")[0]["search_web"].description


def test_a_search_that_fails(fake_openai):
    import httpx2 as httpx
    import openai
    tool, ask = web.search_with_openai(), httpx.Request("POST", "https://x")
    for reply_, cost, why in [
            (openai.APITimeoutError(ask), tool.most_cost, "no answer"),
            (openai.AuthenticationError("bad key", response=httpx.Response(401, request=ask), body=None), 0, "401"),
            (answer(status="incomplete"), COST, "no complete answer"), (answer(text=""), COST, "no complete answer")]:
        fake_openai.reply = reply_
        ok, text, _, spent = tool.call({"query": "x"}, 10)
        assert not ok and why in text and spent == cost


def test_searches_stay_within_the_money(fake_openai, tmp_path):
    rt, w = real([[["search_web", {"query": str(n)}] for n in range(4)], "Done."], tmp_path / "work", limits__money_usd=0.07)
    reply(rt, w.work(), "approved", always=True)
    s = w.work()
    assert s.spent <= s.started["money"] and s.set_aside == 0 and len(fake_openai.asked) >= 2
    assert any("not enough money" in a.result for a in s.actions.values()) or len(fake_openai.asked) == 4


def test_killed_during_a_search(fake_openai, tmp_path, monkeypatch):
    """It is asked again, and the first one is counted at the most it can have cost."""
    from vian import crash, loop

    class Killed(BaseException):
        pass

    def point(name):
        if name == "before_act":
            raise Killed
    rt, w = real([[["search_web", {"query": "mugs"}]], "Done."], tmp_path / "work")
    reply(rt, w.work(), "approved")
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    most = w.tools["search_web"].most_cost
    assert loop.fold(rt.store.entries(w.run_id)).set_aside == most
    monkeypatch.setattr(crash, "point", lambda _: None)
    s = w.work()
    assert s.actions["A1"].effect == "done" and s.set_aside == 0
    assert s.spent == most + COST + sum(d.data["cost"] for d in s.decisions)
