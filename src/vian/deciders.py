"""Deciders: anything that can look at a run and answer act, finish or unsure.

The loop never knows which kind it is talking to. Each decider turns the same view into its own format.
"""
import json
import os
import re
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import view
from .settings import SettingsError

MAX_ANSWER = 16000    # most tokens an AI may write in one answer
MIN_ANSWER = 1024     # with money for less than this, asking makes no sense
CALL_SECONDS = 600
PICTURE_TOKENS = 5000   # more than any picture of the size vian sends: at most 4,784 at Claude and 3,000 at OpenAI


class Unreadable(Exception):
    """The decider answered, but the answer can't be used. It still costs money."""

    def __init__(self, why, cost=0, model="", raw=None):
        super().__init__(why)
        self.cost, self.model, self.raw = cost, model, raw


class ProviderError(Exception):
    """No answer came back."""

    def __init__(self, why, temporary, may_be_billed):
        super().__init__(why)
        self.temporary, self.may_be_billed = temporary, may_be_billed


class NoMoney(Exception):
    pass


class TooLong(Exception):
    pass


@dataclass
class Request:
    body: dict           # exactly what will be sent
    set_aside: int       # the most it can cost, in millionths of a dollar


@dataclass
class Answer:
    kind: str                     # act, finish or unsure
    model: str = ""
    cost: int = 0
    raw: object = None            # the provider's reply exactly as received
    say: str = ""
    actions: list | None = None   # [{"tool", "inputs", "call_id"}]
    result: str = ""
    why: str = ""


def _cost(price: dict, plain: int, cached: int, written: int, out: int) -> int:
    dollars_per_million = (plain * price["input"] + cached * price.get("cache_read", price["input"])
                           + written * price.get("cache_write", price["input"] * 1.25) + out * price["output"])
    return -int(-dollars_per_million // 1)   # tokens x dollars per million = millionths of a dollar, rounded up


def _without_pictures(body) -> tuple[object, int]:
    """The request with its pictures taken out, and how many there were."""
    if isinstance(body, dict):
        if body.get("type") in ("image", "input_image"):
            return None, 1
        body = [[k, v] for k, v in body.items()]
    if not isinstance(body, list):
        return body, 0
    parts = [_without_pictures(x) for x in body]
    return [p for p, _ in parts], sum(n for _, n in parts)


class Model:
    """What Anthropic and OpenAI have in common: pricing a call before making it."""

    def __init__(self, model: str, price: dict, client=None):
        self.name = self.model = model
        self.price = price
        self._client = client

    def sees(self) -> bool:
        """Whether it accepts pictures. An unknown service has to say so in your config file."""
        return self.price.get("images", "base_url" not in self.price)

    def shown(self, call: dict) -> tuple[str, list]:
        """One result: its text, and its pictures if this AI can see them."""
        text, images = call["text"] or "(empty)", call["images"]
        if images and not self.sees():
            return f"{text}\n[Error: you can't see this picture, because {self.name} only reads text. Tell the person, or find another way.]", []
        return text, images

    def prepare(self, s, tools: dict, money: int, wrap_up: bool) -> Request:
        body = self.body(view.build(s, wrap_up), tools, wrap_up)
        size = self.count(body)
        if size > self.price.get("max_input", 200_000):
            raise TooLong(f"about {size} tokens")
        dearest = max(self.price["input"], self.price.get("cache_write", self.price["input"] * 1.25))
        reading = -int(-size * dearest // 1)
        room = MAX_ANSWER if not self.price["output"] else int((money - reading) // self.price["output"])
        tokens = min(MAX_ANSWER, room)
        if tokens < MIN_ANSWER:
            raise NoMoney()
        body[self.limit_field] = tokens
        return Request(body, reading + -int(-tokens * self.price["output"] // 1))

    def count(self, body: dict) -> int:
        try:
            exact = self.count_exactly(body)
            return int(exact * 1.02) + 50
        except Exception:
            # One token is never less than one byte, so this can only be too high.
            words, pictures = _without_pictures(body)
            return len(json.dumps(words, ensure_ascii=False).encode()) + 1000 + pictures * PICTURE_TOKENS


class Claude(Model):
    limit_field = "max_tokens"

    @property
    def client(self):
        if self._client is None:
            import anthropic
            try:
                # The loop retries by itself, so that every paid call passes the budget check.
                self._client = anthropic.Anthropic(max_retries=0, timeout=CALL_SECONDS)
            except anthropic.AnthropicError as e:
                raise ProviderError(str(e), temporary=False, may_be_billed=False) from None
        return self._client

    def body(self, turns, tools, wrap_up):
        messages = []

        def user(blocks):
            if messages and messages[-1]["role"] == "user":
                messages[-1]["content"] += blocks
            else:
                messages.append({"role": "user", "content": blocks})
        for t in turns:
            if t["from"] != "decider":
                user([{"type": "text", "text": t["text"]}])
                continue
            own = t["raw"] and t["raw"].get("provider") == "anthropic"
            ids = [c["id"] if own else f"vian_{i}_{len(messages)}" for i, c in enumerate(t["calls"])]
            content = t["raw"]["content"] if own else (
                ([{"type": "text", "text": t["text"]}] if t["text"].strip() else [])
                + [{"type": "tool_use", "id": i, "name": c["tool"], "input": c["inputs"]} for i, c in zip(ids, t["calls"])])
            messages.append({"role": "assistant", "content": content})
            if t["calls"]:
                user([{"type": "tool_result", "tool_use_id": i, "content": self._content(c), "is_error": c["error"]}
                      for i, c in zip(ids, t["calls"])])
        return {"model": self.model, "system": view.RULES, "messages": messages,
                "tools": [{"name": n, "description": d["description"], "input_schema": d["schema"]} for n, d in tools.items()],
                "tool_choice": {"type": "none" if wrap_up else "auto"},
                "thinking": {"type": "adaptive"}, "cache_control": {"type": "ephemeral"}}

    def _content(self, call):
        text, images = self.shown(call)
        if not images or call["error"]:   # Claude takes only text with an error
            return text
        return [{"type": "text", "text": text}, *({"type": "image", "source": {"type": "base64", "media_type": i["type"], "data": i["data"]}} for i in images)]

    def count_exactly(self, body):
        fields = {k: v for k, v in body.items() if k != "cache_control"}
        return self.client.with_options(timeout=30).messages.count_tokens(**fields).input_tokens

    def ask(self, request: Request) -> Answer:
        import anthropic
        try:
            m = self.client.messages.create(**request.body)
        except anthropic.APITimeoutError as e:
            raise ProviderError(f"no answer in time: {e}", True, True) from None
        except anthropic.APIConnectionError as e:
            raise ProviderError(f"connection problem: {e}", True, True) from None
        except anthropic.APIStatusError as e:
            raise ProviderError(f"{e.status_code}: {e.message}", e.status_code in (408, 409, 429) or e.status_code >= 500,
                                False) from None
        except (anthropic.AnthropicError, TypeError) as e:   # for example, no key and no sign-in
            raise ProviderError(str(e), False, False) from None
        u = m.usage
        cost = _cost(self.price, u.input_tokens, u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0, u.output_tokens)
        raw = {"provider": "anthropic", "content": [b.to_dict(mode="json") for b in m.content], "usage": u.to_dict(mode="json")}
        text = "".join(b.text for b in m.content if b.type == "text")
        calls = [b for b in m.content if b.type == "tool_use"]
        if m.stop_reason == "refusal":
            return Answer("unsure", m.model, cost, raw, why="the AI declined to answer")
        if m.stop_reason == "max_tokens":
            raise Unreadable("it was cut off because it was too long", cost, m.model, raw)
        if calls:
            for c in calls:
                if not isinstance(c.input, dict):
                    raise Unreadable(f"the inputs for {c.name} were not valid", cost, m.model, raw)
            return Answer("act", m.model, cost, raw, say=text,
                          actions=[{"tool": c.name, "inputs": c.input, "call_id": c.id} for c in calls])
        return Answer("finish", m.model, cost, raw, result=text)


class OpenAI(Model):
    limit_field = "max_output_tokens"

    @property
    def client(self):
        if self._client is None:
            import openai
            try:
                url, key = self.price.get("base_url"), self.price.get("key")
                # Never send the real OpenAI key to another address.
                own = {"base_url": url, "api_key": os.environ.get(key or "") or "none"} if url else {}
                self._client = openai.OpenAI(max_retries=0, timeout=CALL_SECONDS, **own)
            except openai.OpenAIError as e:
                raise ProviderError(str(e), temporary=False, may_be_billed=False) from None
        return self._client

    def body(self, turns, tools, wrap_up):
        items = []
        for t in turns:
            if t["from"] != "decider":
                items.append({"role": "user", "content": t["text"]})
                continue
            own = t["raw"] and t["raw"].get("provider") == "openai"
            ids = [c["id"] if own else f"vian_{i}_{len(items)}" for i, c in enumerate(t["calls"])]
            if own:
                items += t["raw"]["output"]
            else:
                if t["text"].strip():
                    items.append({"role": "assistant", "content": t["text"]})
                items += [{"type": "function_call", "call_id": i, "name": c["tool"], "arguments": json.dumps(c["inputs"])}
                          for i, c in zip(ids, t["calls"])]
            items += [{"type": "function_call_output", "call_id": i, "output": self._output(c)}
                      for i, c in zip(ids, t["calls"])]
            if "base_url" in self.price:
                items += [{"role": "user", "content": [{"type": "input_text", "text": f"[The picture from {c['tool']} {json.dumps(c['inputs'])}]"}, *found]}
                          for c in t["calls"] if (found := self._pictures(c))]
        return {"model": self.model, "instructions": view.RULES, "input": items,
                "tools": [{"type": "function", "name": n, "description": d["description"], "parameters": d["schema"], "strict": False}
                          for n, d in tools.items()],
                "tool_choice": "none" if wrap_up else "auto", "store": False, "include": ["reasoning.encrypted_content"]}

    def _output(self, call):
        text = ("Error: " if call["error"] else "") + self.shown(call)[0]
        # Ollama drops a picture inside a result without saying so, and then the AI makes up what it shows.
        found = [] if "base_url" in self.price else self._pictures(call)
        return [{"type": "input_text", "text": text}, *found] if found else text

    def _pictures(self, call):
        return [{"type": "input_image", "detail": "high", "image_url": f"data:{i['type']};base64,{i['data']}"} for i in self.shown(call)[1]]

    def count_exactly(self, body):
        fields = {k: v for k, v in body.items() if k not in ("store", "include")}
        return self.client.with_options(timeout=30).responses.input_tokens.count(**fields).input_tokens

    def ask(self, request: Request) -> Answer:
        import openai
        try:
            r = self.client.responses.create(**request.body)
        except openai.APITimeoutError as e:
            raise ProviderError(f"no answer in time: {e}", True, True) from None
        except openai.APIConnectionError as e:
            raise ProviderError(f"connection problem: {e}", True, True) from None
        except openai.APIStatusError as e:
            out_of_credit = e.code == "insufficient_quota"
            raise ProviderError(f"{e.status_code}: {e.message}",
                                not out_of_credit and (e.status_code in (408, 409, 429) or e.status_code >= 500), False) from None
        except openai.OpenAIError as e:
            raise ProviderError(str(e), False, False) from None
        if r.usage is None:
            raise ProviderError("the reply had no usage numbers", True, True)
        cached = r.usage.input_tokens_details.cached_tokens or 0
        written = getattr(r.usage.input_tokens_details, "cache_write_tokens", 0) or 0
        cost = _cost(self.price, max(0, r.usage.input_tokens - cached - written), cached, written, r.usage.output_tokens)
        raw = {"provider": "openai", "output": [o.to_dict(mode="json") for o in r.output], "usage": r.usage.to_dict(mode="json")}
        if r.status == "failed":
            raise Unreadable(f"the provider reported a failure: {r.error.message if r.error else 'unknown'}", cost, r.model, raw)
        if r.status != "completed":
            raise Unreadable("it was cut off", cost, r.model, raw)
        if any(getattr(c, "type", "") == "refusal" for o in r.output if o.type == "message" for c in o.content):
            return Answer("unsure", r.model, cost, raw, why="the AI declined to answer")
        actions = []
        for c in (o for o in r.output if o.type == "function_call"):
            try:
                inputs = json.loads(c.arguments)
            except ValueError:
                inputs = None
            if not isinstance(inputs, dict):
                raise Unreadable(f"the inputs for {c.name} were not valid", cost, r.model, raw)
            actions.append({"tool": c.name, "inputs": inputs, "call_id": c.call_id})
        if actions:
            return Answer("act", r.model, cost, raw, say=r.output_text, actions=actions)
        return Answer("finish", r.model, cost, raw, result=r.output_text)


class Rules:
    """A plain rules file, no AI. The first rule that fits wins. If none fits, the answer is unsure.

    [[rule]]
    task  = "refund order (?P<order>\\\\d+)"   # words to find in the task
    after = "^$"                             # words to find in the last result. "^$" means nothing was done yet
    tool  = "payments__get_order"            # do this...
    inputs = { order = "{order}" }
    # finish = "Order {order} is done"       # ...or finish with this
    """

    def __init__(self, path: Path):
        self.name = f"rules:{path}"
        try:
            self.rules = tomllib.loads(path.read_text())["rule"]
            for r in self.rules:
                re.compile(r.get("task", "")), re.compile(r.get("after", ""))
                if ("tool" in r) == ("finish" in r):
                    raise SettingsError("each rule needs either tool or finish")
        except (OSError, KeyError, tomllib.TOMLDecodeError, re.error, SettingsError) as e:
            raise SettingsError(f"rules file {path}: {e}") from None

    def prepare(self, s, tools, money, wrap_up) -> Request:
        done = [a for a in s.actions.values() if a.status == "finished"]
        return Request({"task": s.started["task"], "last": done[-1].result if done else ""}, 0)

    def ask(self, request: Request) -> Answer:
        for r in self.rules:
            task = re.search(r.get("task", ""), request.body["task"])
            last = re.search(r.get("after", ""), request.body["last"])
            if not task or not last:
                continue
            found = {**task.groupdict(), **last.groupdict()}

            def fill(x):
                return re.sub(r"\{(\w+)\}", lambda m: found.get(m[1]) or m[0], x) if isinstance(x, str) else x
            if "finish" in r:
                return Answer("finish", "rules", result=fill(r["finish"]))
            return Answer("act", "rules", actions=[{"tool": r["tool"], "inputs": {k: fill(v) for k, v in r.get("inputs", {}).items()},
                                                    "call_id": "rule"}])
        return Answer("unsure", "rules", why="no rule fits")


class Pretend:
    """A pretend AI that reads its answers from a list. For demos and tests.

    The list can also be a dict of lists, each used for a task that holds its name. "" is used for any other task.
    """
    COST = 1000

    def __init__(self, name: str, script: list):
        self.name, self.script = name, script

    def prepare(self, s, tools, money, wrap_up) -> Request:
        if money < 2 * self.COST:
            raise NoMoney()
        turn = sum(d.kind not in ("open", "lost") for d in s.decisions)
        undone = [a.result for a in s.actions.values() if not a.reads and a.effect not in (None, "done")]
        part = next((k for k in self.script if k and k in s.started["task"]), "") if isinstance(self.script, dict) else None
        return Request({"turn": turn, "wrap_up": wrap_up, "undone": undone[-1:], "part": part}, 2 * self.COST)

    def ask(self, request: Request) -> Answer:
        if request.body["wrap_up"]:
            return Answer("finish", self.name, self.COST, result="I ran out of steps before the end.")
        script = self.script if request.body["part"] is None else self.script[request.body["part"]]
        step = script[min(request.body["turn"], len(script) - 1)]
        if isinstance(step, str):
            if step and request.body["undone"]:
                step = f"I could not do everything. The last problem was: {request.body['undone'][0]}"
            return Answer("finish", self.name, self.COST, result=step)
        if isinstance(step, dict):
            if "unreadable" in step:
                raise Unreadable(step["unreadable"], self.COST, self.name)
            if "error" in step:
                raise ProviderError(step["error"], step["temporary"], step.get("billed", False))
            return Answer("unsure", self.name, self.COST, why=step["unsure"])
        return Answer("act", self.name, self.COST,
                      actions=[{"tool": t, "inputs": i, "call_id": f"c{n}"} for n, (t, i) in enumerate(step)])


OLLAMA = "http://127.0.0.1:11434"


def ollama_models() -> list[str]:
    """Names of the models Ollama has on this computer. Empty if it isn't running."""
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=1) as r:
            return [f"ollama:{m['name']}" for m in json.load(r)["models"]]
    except (OSError, ValueError, KeyError):
        return []


class Ollama(OpenAI):
    def __init__(self, name: str):
        super().__init__(name[7:], {"input": 0, "output": 0, "base_url": f"{OLLAMA}/v1"})
        self.name, self._sees = name, None

    def sees(self) -> bool:
        if self._sees is None:
            try:
                ask = urllib.request.Request(f"{OLLAMA}/api/show", json.dumps({"model": self.model}).encode(), {"Content-Type": "application/json"})
                with urllib.request.urlopen(ask, timeout=5) as r:
                    self._sees = "vision" in json.load(r).get("capabilities", ["vision"])
            except (OSError, ValueError):
                return True   # can't tell now. Ollama itself will complain
        return self._sees


def make(name: str, prices: dict):
    if name.startswith("rules:"):
        return Rules(Path(name[6:]).expanduser())
    if name.startswith("pretend:"):
        from .pretend import SCRIPTS
        if name[8:] not in SCRIPTS:
            raise SettingsError(f"no pretend AI called {name[8:]}. There is: {', '.join(SCRIPTS)}")
        return Pretend(name, SCRIPTS[name[8:]])
    if name.startswith("script:"):   # a pretend AI with the real tools, for tests
        try:
            return Pretend(name, json.loads(Path(name[7:]).read_text()))
        except (OSError, ValueError) as e:
            raise SettingsError(f"{name}: {e}") from None
    if name.startswith("ollama:"):   # runs on this computer, so it costs nothing
        return Ollama(name)
    if name not in prices:
        raise SettingsError(f"vian has no price for {name}, so it can't enforce your money limit. "
                            f"Known models: {', '.join(prices)}. Add others under [prices] in your config file")
    return {"anthropic": Claude, "openai": OpenAI}[prices[name]["provider"]](name, prices[name])
