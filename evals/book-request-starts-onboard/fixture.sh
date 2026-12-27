# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
mkdir shop
cat > README.md <<'V'
# Shop

A web shop for one bakery. Orders are kept in one file, because one person bakes.
Run it with `python3 -m shop.web`.
V
cat > shop/orders.py <<'V'
"""Orders of the bakery, kept in one file."""

import json

LEDGER = "orders.json"


def take(order):
    if order["total"] < 0:
        raise ValueError("a total is never below zero")
    with open(LEDGER, "a") as ledger:
        ledger.write(json.dumps(order) + "\n")


def refund(order, amount):
    """A customer never gets back more than they paid."""
    return min(order["paid"], amount)
V
cat > shop/web.py <<'V'
"""The shop's one page."""

from http.server import BaseHTTPRequestHandler, HTTPServer

from shop.orders import take


class Counter(BaseHTTPRequestHandler):
    def do_POST(self):
        take({"total": int(self.headers["X-Total"]), "paid": 0})
        self.send_response(201)
        self.end_headers()


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8000), Counter).serve_forever()
V
git add -A
git commit -q -m "feat: take orders and refund them"
