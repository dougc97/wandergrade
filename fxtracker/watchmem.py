"""The last good copy of Canada's safety notes for each country, kept where a
restart can't wipe it.

Why (2026-12-23): watchouts.py held the notes in memory only. A deploy
restarted the server while Canada's host took no connections from Render, and
JO PK IT GH UZ MM lost their notes, "Avoid all travel" areas included, for
hours, with nothing on the guide saying so.

Two copies, and the newer one is served (watchouts.recall):
  - storage, in Upstash when it is configured (the accounts client,
    accounts._redis):
      wo:<ISO>  {"v": 2, "iso": "JO", "at": <epoch it was fetched>, "pub":
                 <when Canada published that page, canada.stamp>, "wrote": <the
                 day it had written its files' list then in hand, or "">, "payload":
                 <watchouts.from_feed's answer>}, TTL STORE
    Written after every good reading: some 15 a day, 90 when Canada
    republishes many. Read once, whole (about 1 MB), when the server starts;
  - the seed, fxtracker/watchouts_seed.json, committed: the same four for
    each country, fetched by scripts/build_watchouts_seed.py from a machine
    Canada answers. It covers a restart with nothing in storage.
A copy that list (canada.LIST) confirms is served at any age; any other only for KEEP
(30 days): watchouts._in_hand.

Off (ON False) until server.main() calls turn_on(): the tests, the tools and
the newsletter build never see remembered notes. A change to the payload's
shape (watchouts.from_feed) needs VERSION raised and the seed rebuilt.
Never raises.
"""

import json
import os
import re
import threading
import time

from . import accounts
from .advmemory import _boxed

KEY = "wo:"
KEEP = 30 * 24 * 3600        # seconds a copy nothing confirms is believed
STORE = 120 * 24 * 3600      # the key's TTL: longer than any confirmed copy goes unread (canada.NET_DAYS)
BOX = 10.0                   # seconds a read or a write may take
CHUNK = 60                   # countries in one read
MAX_BYTES = 256 * 1024       # a sanity cap: the largest (Colombia's) was 10 KB on 2026-12-23
VERSION = 2
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchouts_seed.json")

ON = False
_lock = threading.Lock()
_seed = None                 # {ISO: {"at", "pub", "wrote", "payload"}} once read


def turn_on():
    """Called by server.main() before it serves, so the seed is read once,
    here, and not by the first render."""
    global ON
    ON = True
    _seed_items()


def _usable(iso, env):
    """(at, payload, pub, wrote) when `env` holds `iso`'s own notes (and isn't
    dated ahead of now, a clock gone wrong), else None."""
    at, p, pub, wrote = (env.get(k) for k in ("at", "payload", "pub", "wrote")) if isinstance(env, dict) else (None,) * 4
    if (isinstance(at, bool) or not isinstance(at, (int, float)) or at > time.time() + 300
            or not isinstance(pub, str) or not isinstance(wrote, str)):
        return None
    return (at, p, pub, wrote) if _own(iso, p) else None


def _own(iso, p):
    """True for a good answer with something in it: never a failed one, a
    dated one (as_of) or an empty one (404, or a page with no notes)."""
    return (isinstance(p, dict) and p.get("iso") == iso and "failed" not in p and "as_of" not in p
            and isinstance(p.get("watchouts"), list) and isinstance(p.get("regional"), list)
            and bool(p["watchouts"] or p["regional"]))


# ---- the seed ----
def _seed_items():
    global _seed
    with _lock:
        if _seed is None:
            try:
                with open(SEED, encoding="utf-8") as f:
                    doc = json.load(f)
                if doc["v"] != VERSION or not isinstance(doc["items"], dict):
                    raise ValueError("not a version %d seed" % VERSION)
                _seed = doc["items"]
            except Exception as e:
                _seed = {}
                print("[watch-memory] no seed: %s: %s" % (type(e).__name__, e), flush=True)
        return _seed


def seed(iso):
    """(at, payload, pub, wrote) from the committed seed, or None. Memory only once
    the file is read (turn_on)."""
    return _usable(iso, _seed_items().get(iso)) if ON else None


def codes():
    """The countries the seed has, whatever its age (none when off or missing)."""
    return _seed_items().keys() if ON else ()


# ---- storage ----
def stored(isos):
    """{ISO: (at, payload, pub, wrote)}: every copy of `isos` storage has. Empty when
    off or not configured, None when storage didn't answer."""
    out, isos = {}, sorted(isos)
    if not ON or not accounts.storage_configured():
        return out
    try:
        for i in range(0, len(isos), CHUNK):
            part = isos[i:i + CHUNK]
            for iso, raw in zip(part, _boxed(lambda: accounts._redis("MGET", *[KEY + c for c in part]), BOX) or ()):
                try:
                    env = json.loads(raw) if raw else None
                except ValueError:
                    env = None
                if isinstance(env, dict) and env.get("v") == VERSION and _usable(iso, env):
                    out[iso] = _usable(iso, env)
    except Exception as e:
        print("[watch-memory] not read: %s: %s" % (type(e).__name__, e), flush=True)
        return None
    return out


def save(iso, at, pub, wrote, payload):
    """Store good notes read at `at`. True when stored. Holds its caller up to
    BOX: canada.py's line, or the thread that read a country there was no copy of."""
    if not ON or not re.fullmatch(r"[A-Z]{2}", iso) or not accounts.storage_configured() or not _own(iso, payload):
        return False
    try:
        raw = json.dumps({"v": VERSION, "iso": iso, "at": at, "pub": pub, "wrote": wrote, "payload": payload},
                         ensure_ascii=False, separators=(",", ":"))
        if len(raw.encode("utf-8")) > MAX_BYTES:       # raises on half an emoji ("\ud83d"), which json.loads lets in
            raise ValueError("%d characters" % len(raw))
        _boxed(lambda: accounts._redis("SET", KEY + iso, raw, "EX", STORE), BOX)
        return True
    except Exception as e:       # the next good reading saves again
        print("[watch-memory] %s not saved: %s: %s" % (iso, type(e).__name__, e), flush=True)
        return False
