"""/health.json — Canada's per-country travel health advice (build_health.py)
— kept fresh by the server itself.

Why not a scheduled GitHub job: its cron fires hours late, its logs are 403
to us, and a commit per refresh would redeploy the site. The service is up
around the clock anyway (it keeps itself warm), and the source is an open-data
API with no key.

The document in hand starts from the committed file, public/health.json, and
the copy any process stored in Upstash (KEY), row by row whichever was read
later (recall). From then on fxtracker/canada.py hands over each page it
reads (take): the pages Canada has changed, and each one once in three weeks,
the same reading that brings the guide its safety notes. So nothing here asks
Canada for anything. West Nile ("w", from ECDC and CDC) is read once a week,
on a thread of its own (start_refresher, Render only).

"built", which readers see as "as of <day>", is the day Canada wrote the
page files' list (canada.LIST) under which every row here was its current
page. It stays at the last such day while a changed page is still to be read,
and while Canada's files stand still (_settle).

The stored copy is tagged with CODE, a hash of the code that builds the rows,
and one built by other code is ignored, so it can't hide a fix to the parsing
rules, or a part of the document the older code didn't know. A deploy that
changes that code starts from the committed file.

Env:
  RENDER                — set by Render: West Nile is read there only, and
                          Canada's pages gone through (server.main, sweep);
  HEALTH_REFRESH=1      — do both anyway (local testing);
  HEALTH_REFRESH_DELAY  — seconds after boot before the first look at West
                          Nile's age (900).
"""

import calendar
import hashlib
import json
import os
import threading
import time

from . import accounts, build_health, canada
from .advmemory import _boxed

HERE = os.path.dirname(os.path.abspath(__file__))


def _code():
    """What builds the document: the page parser, the reason labels it uses
    (advisories.label_reasons — the r chips), and West Nile."""
    h = hashlib.sha1()
    for name in ("build_health.py", "advisories.py", "westnile.py"):
        with open(os.path.join(HERE, name), "rb") as f:
            h.update(name.encode() + b"\0" + f.read())
    return h.hexdigest()[:10]


CODE = _code()
KEY = "health:doc"
MAX_AGE = 7 * 86400   # West Nile's
BOOT_DELAY = 900      # a boot has enough to do
CHECK_EVERY = 6 * 3600
BOX = 10.0            # seconds storage may take

_lock = threading.RLock()     # guards _now and what it holds
_now = {"doc": None,          # the document served: replaced, never edited (the page memo keys on it)
        "pub": {}, "read": {},      # ISO -> when Canada published its page (canada.stamp), when it was read
        "west": 0.0,          # when ECDC and CDC were last asked
        "recalled": False}    # storage has answered
_body = {"doc": None, "bytes": b""}
_running = threading.Lock()   # held while West Nile is read


def busy():
    """True while West Nile is being read and parsed (server._busy_reason)."""
    return _running.locked()


def _epoch(day):
    try:
        return calendar.timegm(time.strptime(day, "%Y-%m-%d"))
    except (TypeError, ValueError):
        return 0.0


def _usable(doc):
    return isinstance(doc, dict) and isinstance(doc.get("c"), dict)


def get_doc():
    """The document in hand, or None without a readable file."""
    if _now["doc"] is None:
        with _lock:
            try:
                with open(build_health.OUT, encoding="utf-8") as f:
                    doc = json.load(f)
                pages = doc.pop("pages", None) or {}
                _now.update(doc=doc, pub=dict(pages.get("pub") or {}),
                            read=dict.fromkeys(doc["c"], _epoch(pages.get("read") or doc.get("built"))))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                print("[health] static copy unreadable: %s" % e, flush=True)
    return _now["doc"]


def get_json_bytes():
    """get_doc() serialized, once per document rather than once per request."""
    doc = get_doc()
    if doc is None:
        return None
    if _body["doc"] is not doc:
        _body.update(doc=doc, bytes=json.dumps(doc, ensure_ascii=False,
                                               separators=(",", ":")).encode("utf-8"))
    return _body["bytes"]


def _put(**new):
    """(under _lock) The document with `new` in it, in place of the last."""
    _now["doc"] = dict(_now["doc"], **new)


# ---- Canada's pages (fxtracker/canada.py) ----
def have(iso):
    """(when the row's page was read, when Canada published it)."""
    get_doc()
    return _now["read"].get(iso, float("-inf")), _now["pub"].get(iso, "")


def take(iso, raw, at, pub):
    """The rows a page canada.py has just read makes. All 229 pages had health
    advice on 2026-12-23, so no page (None), or one without any, is an error
    while the country has a row: files moved or renamed would otherwise empty
    the document a row a minute, and date what is left as current."""
    with _lock:
        had = (get_doc() or {"c": {}})["c"]
        rows = dict(had)
        if raw is not None:
            build_health.add_page(rows, iso, raw)
        if iso in had and (raw is None or iso not in rows):
            raise ValueError("no page" if raw is None else "a page without health advice")
        _now["read"][iso], _now["pub"][iso] = at, pub
        if rows != _now["doc"]["c"]:
            _put(c=dict(sorted(rows.items())))
        _settle()
    _store()


def recall():
    """Storage's rows where they were read later, once (canada.py's line asks
    again until storage answers); and "built" as the page files' list has it now."""
    get_doc()
    if not _now["recalled"]:
        env = {}
        try:
            if accounts.storage_configured():
                env = json.loads(_boxed(lambda: accounts._kv_get(KEY), BOX) or "{}")
            _now["recalled"] = True
        except Exception as e:
            print("[health] stored copy unreadable: %s" % e, flush=True)
        if isinstance(env, dict) and env.get("code") == CODE and _usable(env.get("doc")):
            _merge(env)
        elif env:
            print("[health] stored copy ignored: built by other code (%s, this is %s)"
                  % (env.get("code") if isinstance(env, dict) else None, CODE), flush=True)
    with _lock:
        _settle()


def _merge(env):
    """The stored copy's rows, dates and West Nile where they are newer. Every
    row is then at least as new as in the later of the two documents, so it
    is that one's "built"."""
    doc, read, pub = env["doc"], env.get("read") or {}, env.get("pub") or {}
    with _lock:
        mine = get_doc() or {"built": "", "c": {}}
        later = {i for i, at in read.items() if at > _now["read"].get(i, float("-inf"))}
        later |= {p for p, (host, _label, _head) in build_health.SHARED.items() if host in later}
        rows = {i: r for i, r in mine["c"].items() if i not in later}
        rows.update((i, r) for i, r in doc["c"].items() if i in later)
        _now["read"].update((i, read[i]) for i in later if i in read)
        _now["pub"].update((i, pub.get(i, "")) for i in later if i in read)
        _now["west"] = max(_now["west"], env.get("west") or 0.0)
        west = max(mine.get("w") or {}, doc.get("w") or {}, key=lambda w: str(w.get("built") or ""))
        _now["doc"] = dict(doc, built=max(str(mine.get("built") or ""), str(doc.get("built") or "")),
                           c=dict(sorted(rows.items())), **({"w": west} if west else {}))


def _settle():
    """(under _lock) "built" by the list in hand (the module docstring)."""
    doc, lst = _now["doc"], canada.listed()
    if not doc or not lst:
        return
    day = lst["generated"][:10]
    if any(p and not canada.current(i, *have(i)) for i, p in lst["published"].items()):
        day = min(day, str(doc.get("built") or day))
    if day != doc.get("built"):
        _put(built=day)


def _store():
    """What is in hand, to storage. The next page read stores again if this fails."""
    if not accounts.storage_configured():
        return
    with _lock:
        raw = json.dumps(dict({k: _now[k] for k in ("doc", "pub", "read", "west")}, code=CODE),
                         ensure_ascii=False, separators=(",", ":"))
    try:
        _boxed(lambda: accounts._kv_set(KEY, raw), BOX)
    except Exception as e:
        print("[health] not stored (%s); memory only until the next page" % e, flush=True)


# ---- West Nile ----
def refresh_westnile(force=False):
    """Ask ECDC and CDC once their data, and the last try, are MAX_AGE old (or
    when forced). True when they were asked. What fails, or comes back older,
    keeps what is served (build_health.merge_w)."""
    if not _running.acquire(blocking=False):
        return False
    try:
        doc = get_doc()
        if not doc or not force and time.time() - max(_now["west"], _epoch((doc.get("w") or {}).get("built"))) < MAX_AGE:
            return False
        w = build_health.with_westnile({}, doc, log=lambda m: print(m, flush=True)).get("w")
        with _lock:
            _now["west"] = time.time()
            if w and w is not _now["doc"].get("w"):
                _put(w=w)
        _store()
        return True
    finally:
        _running.release()


def start_refresher():
    """Start West Nile's thread — on Render, or with HEALTH_REFRESH=1; never on
    a laptop by accident. True when started."""
    if not (os.environ.get("RENDER") or os.environ.get("HEALTH_REFRESH") == "1"):
        return False
    # A typo here ("90s") must not stop the server booting: main() calls
    # this before it starts serving.
    try:
        delay = float(os.environ.get("HEALTH_REFRESH_DELAY") or BOOT_DELAY)
        if not 0 <= delay < 10 ** 7:       # "inf" would kill the thread in sleep()
            raise ValueError
    except ValueError:
        print("[health] HEALTH_REFRESH_DELAY=%r isn't a delay in seconds; using %ds"
              % (os.environ.get("HEALTH_REFRESH_DELAY"), BOOT_DELAY), flush=True)
        delay = BOOT_DELAY

    def loop():
        time.sleep(delay)
        while True:
            try:
                refresh_westnile()
            except Exception as e:  # the thread must outlive any one bad check
                print("[health] check failed: %s" % e, flush=True)
            time.sleep(CHECK_EVERY)

    threading.Thread(target=loop, daemon=True, name="health-refresh").start()
    print("[health] West Nile refresher started (first check in %ds)" % delay, flush=True)
    return True
