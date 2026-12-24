"""Each government's last good advisory list, kept in storage so a restart
can't wipe it.

Why (2026-12-13): Germany's feed (advisories.AA_FEED) started answering
automated clients with a 303 to a bot-check page (400 HTML). The server held
its good copy in memory until the next deploy restarted it; from then on the
list was not in hand at all, and while a list was missing every guide on the
site went out with no "Where to stay" (stays, map, Hostelworld/Vrbo/Stay22)
and no tours button. server.py now decides "do not travel" from the lists in
hand when one fails (_dnt_failed), and this module puts the failed list's
last good copy back in hand: saved on every good fetch, read when a fetch
fails with nothing in hand (a boot during an outage), and served marked stale
like an old in-memory copy (server.py _stale: "stale", "stale_age", and the
list's own "fetched" day).

Storage, in Upstash when it is configured (the accounts client,
accounts._redis); nothing otherwise, so local runs and the tests start with
no memory and a failed list is left to the lists in hand:
  advmem:<source>  {"v": 1, "source": "de", "at": <epoch the server fetched
                   it>, "payload": <the list as server.py cached it: the
                   source's own items, its gap-fills (via), the
                   advhistory stamps, "fetched">}
                   TTL KEEP (30 days), set again by every good fetch: a copy
                   older than that is gone from storage (and ignored if read
                   back), so after a restart the lists in hand decide. A
                   copy already in the server's memory has no such limit:
                   it serves until a good fetch replaces it or the server
                   restarts, as an old in-memory copy always has.

Only a source's OWN list is ever saved: server.py saves what it computed for
that source (never Canada's list answering for "de", /api/advisories'
fallback_for, which is never in its cache), and a read checks the payload
says it is that source's. Stored sizes on 2026-12-13: US 94 KB, Canada 42
KB, Germany 41 KB; Upstash's free plan takes 10 MB a request and 100 MB a
record, 500K commands and 10 GB a month. At most one write per source per
successful refresh (ADV_TTL, 6 hours, and each boot), a read only when a
fetch failed with nothing in hand or is still running as
server.ADV_PENDING_MAX nears (at most once per server.ADV_MEM_RETRY), and
Canada's at every boot, before any fetch (server._recall_canada).

Never raises, and never holds its caller past a short time box: storage
down or slow is today's behaviour (the list stays missing, and the lists in
hand decide), never a broken or slow page.
"""

import json
import threading
import time

from . import accounts

KEY = "advmem:"
KEEP = 30 * 24 * 3600        # seconds a copy is kept (the key's TTL) and believed
READ_BOX = 2.0               # seconds a read may hold its caller
WRITE_BOX = 10.0             # seconds a save may take (on its own thread)
MAX_BYTES = 2 * 1024 * 1024  # a sanity cap, far under Upstash's 10 MB request
SOURCES = ("us", "ca", "de")
VERSION = 1


def _boxed(fn, timeout, what="storage"):
    """fn() on a daemon thread, waited for at most `timeout` seconds: its
    result, or its error, or TimeoutError. urllib's timeout is per socket
    read, so a reply trickling in could hold a caller far longer."""
    box = {}

    def run():
        try:
            box["v"] = fn()
        except BaseException as e:  # noqa: BLE001 - handed to the caller
            box["e"] = e
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError("%s took over %.1fs" % (what, timeout))
    if "e" in box:
        raise box["e"]
    return box.get("v")


def _own(source, payload):
    """True when `payload` is `source`'s own list as /api/advisories serves
    it: items in a list, labelled with that source, not another government's
    list standing in for it (fallback_for)."""
    return (isinstance(payload, dict) and payload.get("source") == source
            and isinstance(payload.get("items"), list) and len(payload["items"]) > 0
            and "fallback_for" not in payload)


def save(source, at, payload):
    """Store `payload`, `source`'s list as fetched at `at` (epoch seconds),
    for KEEP seconds. True when stored; False (and a log line) otherwise.
    Never raises."""
    if source not in SOURCES or not accounts.storage_configured():
        return False
    if not _own(source, payload) or not isinstance(at, (int, float)):
        print("[adv-memory] %s not saved: not its own list" % source, flush=True)
        return False
    body = {k: v for k, v in payload.items() if k not in ("stale", "stale_age")}
    try:
        raw = json.dumps({"v": VERSION, "source": source, "at": float(at), "payload": body},
                         ensure_ascii=False, separators=(",", ":"))
        if len(raw.encode("utf-8")) > MAX_BYTES:
            print("[adv-memory] %s not saved: %d bytes" % (source, len(raw)), flush=True)
            return False
        _boxed(lambda: accounts._redis("SET", KEY + source, raw, "EX", KEEP), WRITE_BOX)
        return True
    except Exception as e:     # storage down: the next good fetch tries again
        print("[adv-memory] %s not saved: %s" % (source, e), flush=True)
        return False


def load(source, now=None, timeout=READ_BOX):
    """(at, payload) for `source`'s remembered list, or None: storage not
    configured, down, slow (past `timeout`), the key missing or unreadable,
    not that source's own list, or older than KEEP. Never raises."""
    if source not in SOURCES or not accounts.storage_configured():
        return None
    now = time.time() if now is None else now
    try:
        raw = _boxed(lambda: accounts._redis("GET", KEY + source), timeout)
        env = json.loads(raw) if raw else None
    except Exception as e:
        print("[adv-memory] %s not read: %s" % (source, e), flush=True)
        return None
    if not isinstance(env, dict) or env.get("v") != VERSION or env.get("source") != source:
        return None
    at, payload = env.get("at"), env.get("payload")
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not _own(source, payload):
        return None
    # The key's TTL drops it at 30 days; a copy read back older than that, or
    # dated ahead of now (a clock gone wrong), isn't believed either.
    if not (now - KEEP < at <= now + 300):
        return None
    return float(at), {k: v for k, v in payload.items() if k not in ("stale", "stale_age")}
