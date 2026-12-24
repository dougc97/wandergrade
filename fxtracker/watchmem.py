"""The last good copy of Canada's safety notes for each country, kept where a
restart can't wipe it.

Why (2026-12-23): watchouts.py held the notes in memory only. A deploy
restarted the server while Canada's per-country file hung from Render, and
JO PK IT GH UZ MM lost their notes, "Avoid all travel" areas included, for
hours, with nothing on the guide saying so (the same URLs answered other
machines in half a second; the cause isn't known). watchouts.py now serves
the newest copy from here, with its date, while Canada is slow or failing.

Two copies, and the newer one is served; neither once it is KEEP (30 days) old:
  - storage, in Upstash when it is configured (the accounts client,
    accounts._redis):
      wo:<ISO>  {"v": 1, "iso": "JO", "at": <epoch it was fetched>,
                 "payload": <watchouts.from_feed's answer>}, TTL KEEP
    Written after a good fetch, on a thread of its own, and only when the
    notes changed or the last write is SAVE_EVERY (24 h) old: about 230
    countries a day at most (the free plan has 500K commands a month). Read
    only when Canada is late or failing, boxed to READ_BOX;
  - the seed, fxtracker/watchouts_seed.json, committed: the same payloads,
    fetched by scripts/build_watchouts_seed.py from a machine Canada answers.
    It covers a restart with nothing in storage, and it is what the render
    path uses, since it is in memory.

Off (ON False) until server.main() calls turn_on(): the tests, the tools and
the newsletter build never see remembered notes. A change to the payload's
shape (watchouts.from_feed) needs VERSION raised and the seed rebuilt.
Never raises.
"""

import hashlib
import json
import os
import re
import threading
import time

from . import accounts
from .advmemory import _boxed

KEY = "wo:"
KEEP = 30 * 24 * 3600        # seconds a copy is kept (the key's TTL) and believed
READ_BOX = 2.0               # seconds a read may hold its caller
WRITE_BOX = 10.0             # seconds a save may take (on its own thread)
SAVE_EVERY = 24 * 3600       # an unchanged answer is written again after this long
MAX_BYTES = 256 * 1024       # a sanity cap: the largest (Colombia's) was 10 KB on 2026-12-23
VERSION = 1
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchouts_seed.json")

ON = False
_lock = threading.Lock()
_seed = None                 # {ISO: {"at", "payload"}} once read
_saved = {}                  # ISO -> (when, digest) of this process's last write
_pending = {}                # ISO -> (at, digest, the envelope as text) waiting to be written, the newest only
_writing = [False]           # the writer thread runs


def turn_on():
    """Called by server.main() before it serves, so the seed is read once,
    here, and not by the first render."""
    global ON
    ON = True
    _seed_items()


def _usable(iso, env, now):
    """(at, payload) when `env` holds `iso`'s own notes, fetched under KEEP
    ago (and not dated ahead of now, a clock gone wrong), else None."""
    at, p = (env.get("at"), env.get("payload")) if isinstance(env, dict) else (None, None)
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not (now - KEEP < at <= now + 300):
        return None
    return (at, p) if _own(iso, p) else None


def _own(iso, p):
    """True for a good answer with something in it: never a failed one, an
    old copy (as_of) or an empty one (404, or a page with no notes)."""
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


def seed(iso, now=None):
    """(at, payload) from the committed seed, or None. Memory only once the
    file is read (turn_on)."""
    if not ON:
        return None
    return _usable(iso, _seed_items().get(iso), time.time() if now is None else now)


def codes():
    """The countries the seed has, whatever its age (none when off or missing)."""
    return _seed_items().keys() if ON else ()


# ---- storage ----
def load(iso, now=None, timeout=None):
    """(at, payload) from storage, or None: off, not configured, down, slow
    (past `timeout`, READ_BOX), missing, unreadable or too old."""
    if not ON or not accounts.storage_configured():
        return None
    try:
        raw = _boxed(lambda: accounts._redis("GET", KEY + iso), READ_BOX if timeout is None else timeout)
        env = json.loads(raw) if raw else None
    except Exception as e:
        print("[watch-memory] %s not read: %s: %s" % (iso, type(e).__name__, e), flush=True)
        return None
    if not isinstance(env, dict) or env.get("v") != VERSION or env.get("iso") != iso:
        return None
    return _usable(iso, env, time.time() if now is None else now)


def save(iso, at, payload):
    """Queue a good answer fetched at `at` for storage. True when queued;
    False when there is nothing to do (off, no notes, the same ones written
    under SAVE_EVERY ago) or nobody to do it."""
    if not ON or not re.fullmatch(r"[A-Z]{2}", iso) or not accounts.storage_configured() or not _own(iso, payload):
        return False
    try:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha1(body.encode("utf-8")).hexdigest()    # raises on half an emoji ("\ud83d"), which json.loads lets in
        raw = '{"v":%d,"iso":"%s","at":%r,"payload":%s}' % (VERSION, iso, float(at), body)
        if len(raw.encode("utf-8")) > MAX_BYTES:
            raise ValueError("%d characters" % len(raw))
    except Exception as e:
        print("[watch-memory] %s not saved: %s: %s" % (iso, type(e).__name__, e), flush=True)
        return False
    with _lock:
        last = _saved.get(iso)
        if last and last[1] == digest and at - last[0] < SAVE_EVERY:
            return False
        _pending[iso] = (at, digest, raw)
        if _writing[0]:
            return True
        _writing[0] = True
    try:
        _start(_write)
        return True
    except Exception as e:       # no thread to be had: the next good fetch saves
        _drop(iso, e)
        return False


def _start(fn):
    threading.Thread(target=fn, daemon=True).start()


def _drop(iso, e):
    """The writer is gone or storage is failing: let go of what waits (each is
    saved again by its next good fetch) rather than try it country by country."""
    with _lock:
        _pending.pop(iso, None)
        n = len(_pending)
        _pending.clear()
        _writing[0] = False
    print("[watch-memory] %s not saved: %s: %s%s" % (iso, type(e).__name__, e, " (nor %d more waiting)" % n if n else ""),
          flush=True)


def _write():
    while True:
        with _lock:
            if not _pending:
                _writing[0] = False
                return
            iso = next(iter(_pending))
            at, digest, raw = _pending.pop(iso)
        try:
            _boxed(lambda: accounts._redis("SET", KEY + iso, raw, "EX", KEEP), WRITE_BOX)
        except Exception as e:
            return _drop(iso, e)
        with _lock:
            _saved[iso] = (at, digest)
