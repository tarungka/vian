"""A pretend payment service and pretend AIs, for demos and tests. No real money, no real AI.

The service keeps its own ledger, outside vian's database. It writes down every request it gets,
so a repeated refund would show.
"""
import json
import os
import sys
import time
from pathlib import Path

from .tools import Tool


class Payments:
    def __init__(self, ledger: Path):
        self.ledger = ledger

    def sent(self) -> list[dict]:
        if not self.ledger.exists():
            return []
        return [json.loads(line) for line in self.ledger.read_text().splitlines()]

    def _write(self, line: dict):
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        with open(self.ledger, "a") as f:
            f.write(json.dumps(line) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def get_order(self, order: str) -> str:
        back = sum(r["amount"] for r in self.sent() if r["order"] == order)
        return json.dumps({"order": order, "paid": 20, "refunded": back, "item": "a blue mug, arrived broken"})

    def refund(self, order: str, amount: float, request_id: str) -> str:
        self._write({"order": order, "amount": amount, "id": request_id})
        return f"Refunded ${amount:g} for order {order}"

    def refund_once(self, order: str, amount: float, request_id: str) -> str:
        if any(r["id"] == request_id for r in self.sent()):
            return f"Already refunded ${amount:g} for order {order}"
        return self.refund(order, amount, request_id)

    def find_refund(self, request_id: str) -> str:
        return json.dumps({"found": any(r["id"] == request_id for r in self.sent())})

    def tools(self, limit: str = "3s") -> dict[str, Tool]:
        order = {"type": "string"}
        change = {"type": "object", "properties": {"order": order, "amount": {"type": "number", "exclusiveMinimum": 0},
                                                   "request_id": {"type": "string"}},
                  "required": ["order", "amount", "request_id"], "additionalProperties": False}

        def fn(work, before=0.0, after=0.0):
            def call(inputs, _limit):
                time.sleep(before)
                text = work(**inputs)
                time.sleep(after)
                return True, text
            return call

        def refuse(_inputs, _limit):
            return False, "the card was declined"
        checked = {"lookup": "complete", "lookup_with": "find_refund", "id_input": "request_id"}
        found = [
            Tool("get_order", "Look up an order.", {"type": "object", "properties": {"order": order}, "required": ["order"],
                                                    "additionalProperties": False}, fn(self.get_order), only_reads=True, time_limit=limit),
            Tool("find_refund", "Look up a refund by its ID.", {"type": "object", "properties": {"request_id": {"type": "string"}},
                                                               "required": ["request_id"]}, fn(self.find_refund), only_reads=True),
            Tool("refund", "Send money back for an order.", change, fn(self.refund), time_limit=limit, **checked),
            Tool("refund_allowed", "Send money back. Allowed ahead of time.", change, fn(self.refund), approval="allow", time_limit=limit, **checked),
            Tool("refund_once", "Send money back. The service ignores a repeated ID.", change, fn(self.refund_once),
                 approval="allow", id_input="request_id", ignores_repeat_id=True, time_limit=limit),
            Tool("refund_blind", "Send money back. The service can't be asked about it later.", change, fn(self.refund),
                 approval="allow", id_input="request_id", time_limit=limit),
            Tool("refund_slow", "Send money back, but answer too late.", change, fn(self.refund, after=60), approval="allow",
                 **checked, time_limit="1s"),
            Tool("refund_broken", "Always fails.", change, refuse, approval="allow", time_limit=limit, **checked),
        ]
        return {t.name: t for t in found}


ORDER = {"order": "52"}
BACK = {"order": "52", "amount": 20}


def _refund(tool):
    return [[["get_order", ORDER]], [[tool, BACK]], "Order 52 was refunded $20 because the mug arrived broken."]


SCRIPTS = {
    "refund": _refund("refund"),
    "allowed": _refund("refund_allowed"),
    "once": _refund("refund_once"),
    "blind": _refund("refund_blind"),
    "slow": _refund("refund_slow"),
    "mixed": [[["get_order", ORDER], ["get_order", {"order": "53"}], ["refund_allowed", BACK], ["get_order", ORDER]],
              "Checked both orders and refunded one."],
    "circles": [[["get_order", ORDER]]],
    "busy": [[["get_order", {"order": str(n)}]] for n in range(200)],
    "failing": [[["refund_broken", {"order": str(n), "amount": 1}]] for n in range(50)],
    "nonsense": [{"unreadable": "it was not valid"}],
    "unsure": [{"unsure": "never seen this before"}],
    "down": [{"error": "503: overloaded", "temporary": True}],
    "no_key": [{"error": "401: no key", "temporary": False}],
    "greedy": [[["get_order", {"order": str(n)}] for n in range(11)], "Done."],
    "unknown_tool": [[["launch_rocket", {}]], "I could not do that."],
    "bad_inputs": [[["refund_allowed", {"order": 52}]], "I could not do that."],
    "empty": ["", "Now I have an answer."],
}


def serve(ledger: str) -> None:
    """The same service as a real MCP tool server: python -m vian.pretend <ledger file>"""
    from mcp.server import MCPServer
    server, service = MCPServer("payments"), Payments(Path(ledger))
    for work, about in ((service.get_order, "Look up an order."), (service.refund, "Send money back for an order."),
                        (service.find_refund, "Look up a refund by its ID.")):
        server.tool(description=about)(work)
    server.run("stdio")


if __name__ == "__main__":
    serve(sys.argv[1])
