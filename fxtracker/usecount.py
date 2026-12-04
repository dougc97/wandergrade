"""Anonymous daily counts of the Wander List globe (round 20, Doug
2026-11-29: "Anonymous daily counts"): how many page views showed the globe
(globe_open) and how many globe share images were made (globe_image), two
numbers a day and nothing else. No ID, no IP address, no cookie: record()
takes the event's name and the time, never the request, and the client
(app.js wlCount) sends the name alone, without credentials or a referrer.

A ping (server.py POST /api/count) only touches memory, under one lock:
this process's day total (the cap) and a pending delta per (event, day).
One daemon worker swaps the pending deltas out and flushes each to Upstash
(the accounts client, accounts._redis) as SET key 0 EX TTL NX + INCRBY key
delta, plus EXPIRE key TTL when the total equals the delta (the key expired
between the two), so a burst costs two or three commands, not two or three a
ping, and a ping never waits on the network. Storage not configured, or an
Upstash error: the delta stays only in this process's day totals (_mine,
what the report falls back to), never retried, so nothing counts twice.

  uc:<event>:<YYYY-MM-DD>   one day's count (UTC), TTL 400 days

DAILY_CAP per event per UTC day per process protects the shared Upstash
(the accounts, health.json and the advisory record live there too) from a
script posting in a loop; nothing under it is dropped.

The report (server.py GET /api/count, unlinked and public by Doug's approval
4: two numbers a day, nothing personal) is body(): the last 30 days newest
first from one MGET, memoised MEMO_TTL; Upstash failing, this process's own
counts and "stored": false. scripts/dev/globe_counts_report.py prints it.
"""
import json
import threading
import time

from . import accounts

EVENTS = ("globe_open", "globe_image")
DAILY_CAP = 500
TTL = 400 * 86400
MAX_BODY = 32          # bytes: a ping's body is one event name
MEMO_TTL = 60          # seconds a report is reused
KEEP_DAYS = 31         # this process's own day totals kept (the report reads 30)

_cv = threading.Condition(threading.Lock())
_mine_n = {}           # (event, day) -> this process's count that day (the cap; the fallback report)
_pending = {}          # (event, day) -> delta not yet flushed
_busy = False          # the worker is flushing a batch
_worker = None
_memo_lock = threading.Lock()
_memo = {"at": 0.0, "key": None, "days": None, "stored": None}


def _day(now=None):
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() if now is None else now))


def key(event, now=None):
    """The Upstash key of `event`'s count on the UTC day of `now`."""
    return "uc:%s:%s" % (event, _day(now))


def record(event, now=None):
    """Count one `event` (one of EVENTS) for the UTC day of `now`. True when
    counted; False for an unknown event or when the day's cap is reached.
    Memory only: the worker writes it out."""
    if event not in EVENTS:
        return False
    day = _day(now)
    k = (event, day)
    with _cv:
        n = _mine_n.get(k, 0)
        if n >= DAILY_CAP:
            return False
        _mine_n[k] = n + 1
        _pending[k] = _pending.get(k, 0) + 1
        if len(_mine_n) > 2 * len(EVENTS) * KEEP_DAYS:
            cut = _day((time.time() if now is None else now) - KEEP_DAYS * 86400)
            for old in [x for x in _mine_n if x[1] < cut]:
                _mine_n.pop(old, None)
        _start_locked()
        _cv.notify_all()                      # the worker (drain() may be waiting too)
    return True


def _start_locked():
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_run, name="usecount", daemon=True)
        _worker.start()


def _run():
    global _pending, _busy
    while True:
        with _cv:
            while not _pending:
                if _busy:
                    _busy = False
                    _cv.notify_all()          # drain()
                _cv.wait()
            batch, _pending = _pending, {}
            _busy = True
        for (event, day), n in sorted(batch.items()):
            _flush(event, day, n)


def _flush(event, day, n):
    k = "uc:%s:%s" % (event, day)
    if accounts.storage_configured():
        try:
            accounts._redis("SET", k, 0, "EX", TTL, "NX")
            if int(accounts._redis("INCRBY", k, n)) == n:
                accounts._redis("EXPIRE", k, TTL)
        except Exception:
            return                            # kept in _mine_n alone; never retried
    _memo_add(event, day, n)


def _memo_add(event, day, n):
    """A flushed delta into the kept report, in place: a report read after a
    burst of pings costs no new MGET (clearing it did, after every flush). A
    report of this process's own counts (stored False) already has the delta
    (record() counts it at once): re-read instead, which is no Upstash call
    when storage isn't configured."""
    with _memo_lock:
        rows = _memo["days"]
        if not _memo["stored"]:
            _memo["at"] = 0.0
        elif rows:
            _memo["days"] = [dict(r, **{event: r[event] + n}) if r["d"] == day else r for r in rows]


def drain(timeout):
    """Tests: return once nothing is pending and the worker is idle, or after
    `timeout` seconds."""
    end = time.time() + timeout
    with _cv:
        while _pending or _busy:
            left = end - time.time()
            if left <= 0:
                return
            _cv.wait(left)


def _mine():
    with _cv:
        return dict(_mine_n)


def _memo_clear():
    with _memo_lock:
        _memo["at"] = 0.0


def counts(days=30, now=None):
    """(rows, stored): the last `days` UTC days, newest first, each
    {"d": "YYYY-MM-DD", "globe_open": n, "globe_image": n}. From Upstash in one
    MGET (stored True), memoised MEMO_TTL; Upstash not configured or failing,
    this process's own counts (stored False)."""
    t = time.time() if now is None else now
    ds = [_day(t - i * 86400) for i in range(days)]
    with _memo_lock:
        if _memo["key"] == (days, ds[0]) and t - _memo["at"] < MEMO_TTL and _memo["days"] is not None:
            return _memo["days"], _memo["stored"]
    vals, stored = None, False
    if accounts.storage_configured():
        try:
            got = accounts._redis("MGET", *["uc:%s:%s" % (e, d) for d in ds for e in EVENTS])
            if isinstance(got, list) and len(got) == len(ds) * len(EVENTS):
                vals, stored = [int(v or 0) for v in got], True
        except Exception:
            vals = None
    if vals is None:
        mine = _mine()
        vals = [mine.get((e, d), 0) for d in ds for e in EVENTS]
    rows = []
    for i, d in enumerate(ds):
        row = {"d": d}
        for j, e in enumerate(EVENTS):
            row[e] = vals[i * len(EVENTS) + j]
        rows.append(row)
    with _memo_lock:
        _memo.update(at=t, key=(days, ds[0]), days=rows, stored=stored)
    return rows, stored


def body():
    """GET /api/count's JSON: {"days": counts(30), "stored": bool, "cap":
    DAILY_CAP} (a day at the cap may have had more)."""
    rows, stored = counts(30)
    return json.dumps({"days": rows, "stored": stored, "cap": DAILY_CAP}, separators=(",", ":")).encode("utf-8")
