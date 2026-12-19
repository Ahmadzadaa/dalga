"""Server-only boundary. Client and classifier never see a capability token."""
import http.client
import json
import re
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from .domain import ALLOWED


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


TURN_BUDGET = 16.0      # seconds for all account calls of one turn; the evaluator's limit is 20 s
READ_TIMEOUT = 6.0
WRITE_TIMEOUT = 8.0


def validate_base(base):
    # The organizer may publish the account service over plain HTTP; the base URL is never user input.
    u = urlsplit(base)
    if (not u.hostname or u.username or u.password or u.query or u.fragment
            or u.scheme not in ("http","https")):
        raise ValueError("HP_URL must be an http(s) base URL without credentials or query")
    return base.rstrip("/")


def call(url, data=None, token=None, timeout=3):
    headers = {"Accept":"application/json","Content-Type":"application/json"}
    if token:
        headers["Authorization"] = "Bearer "+token
    try:
        req = urllib.request.Request(url, None if data is None else json.dumps(data).encode(), headers)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        try:
            res = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            res = e
        with res:
            value = json.loads(res.read(262144))
            if isinstance(value, dict):
                return res.code, value
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        pass
    return 0, {}


def valid_account(a):
    return (isinstance(a,dict) and isinstance(a.get("account_id"),str) and bool(a["account_id"])
            and all(type(a.get(k)) is int and a[k]>=0 for k in ("mobile_q","wallet_q","version"))
            and isinstance(a.get("tariff"),str) and re.fullmatch("[A-Z]{2,6}-[0-9]{2}",a["tariff"])
            and type(a.get("roaming_active")) is bool and a.get("line_status") in ("active","outgoing_blocked")
            and "last_receipt" in a and (a["last_receipt"] is None or isinstance(a["last_receipt"],dict))
            and isinstance(a.get("packs"),list) and all(
                isinstance(p,dict) and isinstance(p.get("pack_id"),str) and p["pack_id"] in ALLOWED and
                type(p.get("auto_renew")) is bool and type(p.get("used_pct")) is int
                and 0<=p["used_pct"]<=100 for p in a["packs"]))


class Account:
    def __init__(self, base, token):
        self.base = base
        self._token = token
        self._deadline = time.monotonic() + TURN_BUDGET

    def _left(self):
        return self._deadline - time.monotonic()

    def read(self):
        # GET is safe to repeat: one retry on a timeout, a dropped connection or a 5xx.
        for attempt in range(2):
            left = self._left()
            if left < 1:
                return None
            code, a = call(self.base+"/account", token=self._token, timeout=min(READ_TIMEOUT, left))
            if code==200:
                return a if valid_account(a) else None
            if code and code < 500:
                return None
        return None

    def activate(self, body):
        # Never retried. Leave time for the GET that reconciles an unknown outcome.
        if self._left()<5:
            return 0, {}
        timeout = max(1.0, min(WRITE_TIMEOUT, self._left()-4))
        return call(self.base+"/activate", body, self._token, timeout=timeout)
