"""Pictures: read, saved in the journal, and sent to an AI that can see."""
import base64
import io
import json
import random

import pytest
from PIL import Image

from tests.conftest import real
from vian import deciders, loop, monitor, settings, tools, view


def draw(size=(40, 20), kind="PNG", mode="RGB", **more):
    out = io.BytesIO()
    Image.new(mode, size, (255, 0, 0, 128)[:len(mode)] if mode != "L" else 9).save(out, kind, **more)
    return out.getvalue()


def opened(found):
    return Image.open(io.BytesIO(base64.b64decode(found["data"])))


@pytest.mark.parametrize("kind", ["PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF"])
def test_every_kind_becomes_one_that_all_services_accept(kind):
    found, words = tools.picture(draw(kind=kind))
    assert words == "40 x 20" and opened(found).format == ("JPEG" if kind == "JPEG" else "PNG") and opened(found).size == (40, 20)


def test_big_damaged_and_strange_pictures(monkeypatch):
    found, words = tools.picture(draw((4000, 1000)))
    assert words == "4000 x 1000, shown at 2000 x 500" and opened(found).size == (2000, 500)
    noise = io.BytesIO()
    Image.frombytes("RGB", (1500, 1500), random.Random(1).randbytes(1500 * 1500 * 3)).save(noise, "PNG")
    assert len(tools.picture(noise.getvalue())[0]["data"]) < 4_000_000
    assert opened(tools.picture(draw(mode="RGBA"))[0]).mode == "RGBA"
    exif = Image.Exif()
    exif[0x0112], exif[0x010F] = 6, "secret camera"
    turned, _ = tools.picture(draw(kind="JPEG", exif=exif))
    assert opened(turned).size == (20, 40) and not opened(turned).getexif(), "turned the right way up, with nothing hidden left in it"
    for bad, why in ((draw()[:60], "damaged"), (b"hello", "not a picture"), (b"", "not a picture"), (b"<svg/>", "not a picture"), (draw((300, 300))[:-30], "damaged")):
        with pytest.raises(ValueError, match=why):
            tools.picture(bad)
    monkeypatch.setattr(tools, "PICTURE_PIXELS", 100)
    with pytest.raises(ValueError, match="too big"):
        tools.picture(draw())


@pytest.fixture
def seen(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "a.png").write_bytes(draw((300, 300)))
    (work / ".hidden.png").write_bytes(draw())
    rt, w = real([[["view_image", {"path": "a.png"}], ["view_image", {"path": ".hidden.png"}], ["view_image", {"path": "none"}]], "Red."], work)
    return rt, w, w.work()


def test_the_journal_keeps_the_picture(seen):
    rt, w, s = seen
    assert s.waits == 1 and [a.effect for a in s.actions.values()] == ["done", "not_done", "not_done"]
    again = loop.fold(rt.store.entries(w.run_id))
    assert again.actions["A1"].images == s.actions["A1"].images and opened(again.actions["A1"].images[0]).size == (300, 300)
    parts = monitor.behind(rt.store.entries(w.run_id), "A1", w.run_id)
    assert next(p for p in parts if p["name"] == "Result")["images"] == s.actions["A1"].images


def test_each_service_gets_it_in_its_own_format(seen):
    rt, w, s = seen
    turns, data = view.build(s), s.actions["A1"].images[0]["data"]
    claude = deciders.Claude("claude-x", {"input": 1, "output": 1})
    results = claude.body(turns, {}, False)["messages"][2]["content"]
    assert results[0]["content"][1] == {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}
    assert isinstance(results[1]["content"], str) and results[1]["is_error"]
    gpt = deciders.OpenAI("gpt-x", {"input": 1, "output": 1})
    out = [i for i in gpt.body(turns, {}, False)["input"] if i.get("type") == "function_call_output"]
    assert out[0]["output"][1] == {"type": "input_image", "detail": "high", "image_url": "data:image/png;base64," + data} and out[1]["output"].startswith("Error: ")


def test_other_services_get_it_in_a_message_of_its_own(seen):
    s = seen[2]
    other = deciders.OpenAI("x", {"input": 0, "output": 0, "base_url": "http://x/v1", "images": True})
    items = other.body(view.build(s), {}, False)["input"]
    at = next(n for n, i in enumerate(items) if i.get("role") == "user" and isinstance(i["content"], list))
    assert all(isinstance(i["output"], str) for i in items if i.get("type") == "function_call_output")
    assert items[at - 1]["type"] == "function_call_output" and items[at]["content"][1]["type"] == "input_image" and "a.png" in items[at]["content"][0]["text"]


def test_an_ai_that_can_not_see_is_told(seen):
    s = seen[2]
    blind = deciders.OpenAI("words-only", {"input": 1, "output": 1, "base_url": "http://x/v1"})
    body = json.dumps(blind.body(view.build(s), {}, False))
    assert "input_image" not in body and "words-only only reads text" in body
    assert deciders.OpenAI("x", {"base_url": "http://x/v1", "images": True}).sees()


def test_a_picture_is_not_counted_letter_by_letter(seen, monkeypatch):
    m = deciders.OpenAI("x", {"input": 0, "output": 0, "base_url": "http://x/v1", "images": True})

    def broken(_):
        raise OSError
    monkeypatch.setattr(m, "count_exactly", broken)
    s = seen[2]
    s.actions["A1"].images[0]["data"] *= 1000
    assert deciders.PICTURE_TOKENS < m.count(m.body(view.build(s), {}, False)) < deciders.PICTURE_TOKENS + 6000


def test_ollama_says_whether_a_model_can_see(monkeypatch):
    for kinds, sees in ((["completion"], False), (["completion", "vision"], True)):
        monkeypatch.setattr(deciders.urllib.request, "urlopen", lambda *_, **__: io.BytesIO(json.dumps({"capabilities": kinds}).encode()))
        assert deciders.make("ollama:x", {}).sees() is sees


def test_the_setting(home):
    home.mkdir()
    (home / "config.toml").write_text('[prices.x]\nprovider = "openai"\ninput = 1\noutput = 1\nimages = "yes"')
    with pytest.raises(settings.SettingsError, match="images"):
        settings.prices(settings.load())


def test_a_picture_from_an_mcp_server(tmp_path):
    (tmp_path / "server.py").write_text(f"""
from mcp.server import MCPServer
from mcp.types import ImageContent, TextContent
s = MCPServer("camera")
@s.tool(description="Take a picture")
def snap():
    return [TextContent(type="text", text="here"), ImageContent(type="image", data={base64.b64encode(draw()).decode()!r}, mimeType="image/png"),
            ImageContent(type="image", data="AAAA", mimeType="image/png")]
s.run("stdio")
""")
    import sys
    found, servers, _ = tools.install({"camera": {"command": [sys.executable, str(tmp_path / "server.py")]}}, tmp_path, "30s")
    ok, text, images = found["camera__snap"].call({}, 20)
    servers[0].close()
    assert ok and text == "here\n[picture, 40 x 20]\n[image left out]" and opened(images[0]).size == (40, 20)
