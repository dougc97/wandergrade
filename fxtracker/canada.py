"""Canada's page files, which the safety notes and /health.json are read from:
one file per country, the list written with them, and the one gate every
request to their host goes through.

Canada has two lists since 2026-12-09, and this module has only the old one.
LIST, on the page files' host, says when each file (PAGE) was last published.
The file carries that same date, so a copy of it is Canada's current one for
as long as LIST names no later date (current), and only a file LIST says has
changed is asked for again. The other, on another host, is where Canada's
levels come from now: an ordinary feed like the US's (advisories.CA_FEED,
server.py). It dates Canada's website, which moved on when these files stood
still: by its dates every copy would read as out of date for good, and the
host that cuts us off would be asked for 230 files that never change. So
nothing here reads it, and its failures and this gate don't touch each other.

Why the gate (Render's log of 2026-12-17 to 24): Canada's host stops taking an
address's connections when it asks too much. The weekly health refresh, half
a second a page, was cut off four times a day; on Dec 23 so was a queue of
pages 5 s apart, at about the 13th. It then answers nothing for anything
from minutes to many hours, whether asked meanwhile or not. So:

  * the line (step, on a thread of its own: start) makes at most one request
    a GAP: LIST every LIST_TTL, and first thing after a boot or a refusal;
    else one page: a country a reader opened (want), then the pages LIST says
    have changed, the highest levels first, then the safety net, every page
    re-read once in NET_DAYS even so, in case one ever changes without its
    date;
  * no answer, or a 429, shuts the gate to every request for SHUT, twice as
    long each time up to SHUT_MAX (_heard); LIST then goes first;
  * a page read goes to everything that keeps something of it (takers): the
    notes (watchouts.take) and its row of /health.json (health.take).

No reader waits for the line. The only requests out of turn are for a country
there is no copy of at all (watchouts.lookup), READERS a minute at most.

What LIST said last is kept in storage (KEY), so a restart knows which copies
are current before Canada answers, or while it refuses.

Off until server.main() calls start(): the tools, the tests and the
newsletter build ask as they always did, and have no list in hand.
"""

import collections
import datetime
import hashlib
import json
import re
import threading
import time

from . import accounts, rates
from .advmemory import KEEP, READ_BOX, WRITE_BOX, _boxed

LIST = "https://data.international.gc.ca/travel-voyage/index-alpha-eng.json"
PAGE = "https://data.international.gc.ca/travel-voyage/cta-cap-{iso}.json"
MIN = 150                # countries in a whole list of Canada's, this one or the levels' (229 on 2026-12-24)
KEY = "ca:pages"         # {"at": when LIST was read, "generated", "published"}, about 6 KB, for KEEP (30 days)

GAP = 60.0               # seconds between two requests of the line: a guess with a wide margin (12 a
                         # minute was refused, and the week's work is some 15 pages a day)
READERS = 4              # requests in any GAP at which a reader's page waits its turn in the line instead
SHUT, SHUT_MAX = 1800.0, 6 * 3600.0     # seconds the gate stays shut: the first time, and at most
BAD = 4                  # other failures in a row (a 5xx, a page that isn't JSON) that shut it too
SOONER = 600.0           # seconds between two tries of LIST while there is no copy of it at all, shut or not
LIST_TTL = 6 * 3600
LAG = 3600               # seconds until the line asks again for a page that failed or was older than the list says
                         # (Canada writes its files every 20 minutes, a changed page mostly within 21 of its date,
                         # one in 170 over 40) ...
LAG_MAX = 86400          # ... twice as long each time up to this: 60 files that stay behind took every minute there is
DAY = 86400
NET_DAYS = 21
FROZEN_DAYS = 7          # LIST not rewritten for longer dates everything read under it (frozen);
                         # None: never say so
BOX = 45.0               # seconds until a request is written off (rates.TIMEOUT is per read: a trickle never ends)
_MONTHS = {m: i for i, m in enumerate("January February March April May June July August September October November "
                                      "December".split(), 1)}

_lock = threading.Condition()   # guards what follows; notified when there may be something to do
_gate = {"until": None, "hold": SHUT, "at": float("-inf"), "bad": 0}    # until: when it may reopen (None: open)
_sent = collections.deque([float("-inf")], maxlen=READERS)      # when the last requests were made
_wanted = {}             # countries readers opened whose copy isn't current, in order
_later = {}              # country whose page failed or lagged -> (the date the list had for it, when the line may ask
                         # for it again, how long that wait is): _put_off
_line = {"on": False, "sweep": False, "owe": True, "list": float("-inf"), "said": None, "look": False}     # owe: the
                         # list is to be asked for whatever its age (a boot, a try that failed); list: its last try;
                         # said: _landed's last; look: a reader wanted a page since the line last looked
takers = ()              # what keeps something of a page: modules with have, take and recall (server.py names them)
_list = None             # (when LIST was read, what it says: fetch_list), replaced whole
_recalled = [False]      # storage has said what it has of it


class Shut(RuntimeError):
    """Canada wasn't asked: the gate is shut, or enough was asked this minute."""


# ---- the list ----
def rows(raw):
    """[(ISO, row)] of a list Canada sent: LIST, or the levels' (advisories.
    CA_FEED), which has the same rows. ValueError for one of fewer than MIN
    countries, an error page included: what it leaves out would read as not
    rated, or as having no page."""
    data = raw.get("data") if isinstance(raw, dict) else None
    out = []
    for v in (data.values() if isinstance(data, dict) else data if isinstance(data, list) else ()):
        iso = str(v.get("country-iso") or "").strip().upper() if isinstance(v, dict) else ""
        if len(iso) == 2 and v.get("advisory-state") is not None:
            out.append((iso, v))
    if len(out) < MIN:
        raise ValueError("Canada's list has %d countries in it" % len(out))
    return out


def fetch_list():
    """What LIST says: {"generated": "2026-12-09 12:40", when Canada wrote it,
    "published": {ISO: "2026-12-01 06:46"}, when each page changed, the highest
    levels first (the order they are read in)}. A row without a date has "".
    Raises what went wrong. A list that doesn't say when it was written is
    one: Canada's new list doesn't, and should LIST's address answer with it
    one day, its dates would send us for every page there is, every day."""
    raw = ask(LIST)
    found = sorted(rows(raw), key=lambda r: (-int(r[1]["advisory-state"]), r[0]))
    dates = {iso: stamp((v.get("eng") or {}).get("friendly-date")) or _minute(v.get("date-published")) for iso, v in found}
    generated = written(raw)
    if not generated:
        raise ValueError("Canada's list doesn't say when it was written")
    return {"generated": generated, "published": dates}


def _read_list():
    """LIST, in hand and in storage."""
    global _list
    _list = got = (time.time(), fetch_list())
    if accounts.storage_configured():
        try:
            _boxed(lambda: accounts._redis("SET", KEY, json.dumps(dict(got[1], at=got[0]), separators=(",", ":")), "EX", KEEP), WRITE_BOX)
        except Exception as e:      # the next one is stored again
            print("[canada] page files' list not stored: %s: %s" % (type(e).__name__, e), flush=True)


def recall():
    """What storage has, before Canada is asked: LIST as last read, unless one
    was read meanwhile, then what the takers keep. Each asks until storage has
    answered."""
    global _list
    if not _recalled[0]:
        try:
            got = _boxed(lambda: accounts._redis("GET", KEY), READ_BOX) if accounts.storage_configured() else None
            _recalled[0] = True
            env = json.loads(got or "{}")
            at = env.get("at", 0)
            if time.time() - KEEP < at <= time.time() + 300 and env["generated"] and len(env["published"]) >= MIN and not _list:
                _list = (at, {k: env[k] for k in ("generated", "published")})
        except Exception as e:
            print("[canada] page files' list not read from storage: %s: %s" % (type(e).__name__, e), flush=True)
    for t in takers:
        t.recall()


def in_hand():
    """(when LIST was read, what it said: fetch_list), or None."""
    return _list


def listed():
    """What the list in hand says (fetch_list), or None without one."""
    return _list[1] if _list else None


def stamp(text):
    """A page's or a list row's "friendly-date" ("December 1, 2026 06:46 EST",
    Ottawa's time, the same words in both) as "2026-12-01 06:46", or ""."""
    m = re.match(r"\s*([A-Z][a-z]+) (\d{1,2}), (\d{4}) (\d\d:\d\d)\b", text if isinstance(text, str) else "")
    return "%s-%02d-%02d %s" % (m.group(3), _MONTHS[m.group(1)], int(m.group(2)), m.group(4)) if m and m.group(1) in _MONTHS else ""


def page_date(raw):
    """When Canada published the page it sent, as stamp() writes it, or ""."""
    d = raw.get("data") if isinstance(raw, dict) else None
    eng = d.get("eng") if isinstance(d, dict) else None
    return stamp(eng.get("friendly-date")) if isinstance(eng, dict) else ""


def _minute(obj):
    """{"date": "2026-12-09 12:40:17", …}, as Canada's files write a time
    (Ottawa's, as in stamp), as "2026-12-09 12:40", or ""."""
    at = obj.get("date") if isinstance(obj, dict) else None
    return at[:16] if isinstance(at, str) and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d", at) else ""


def written(raw):
    """When Canada wrote the file it sent, a page or LIST, or "". The levels'
    list says only when it was asked for ("date-created"), which is no answer
    to this."""
    meta = raw.get("metadata") if isinstance(raw, dict) else None
    return _minute(meta.get("generated")) if isinstance(meta, dict) else ""


def _published(iso):
    """When LIST says `iso`'s page was last published: "" when nothing says,
    None when it has no such country (so there is no page)."""
    lst = listed()
    return lst["published"].get(iso) if lst else ""


def countries():
    """The countries that have a page, by the list in hand (none without one)."""
    return set((listed() or {"published": ()})["published"])


def unlisted(iso):
    """True when the list is in hand and has no such country."""
    return _published(iso) is None


def current(iso, at, pub):
    """True when a copy of `iso`'s page, read at `at` and published `pub`, is
    Canada's page of now as far as anyone can tell. By the page's own date,
    not by when it was read: the file stood still from 2026-12-09, so a copy
    read on the 23rd is older than a page the list later dates the 15th. A
    copy dated later than the list has it is ahead of the list only when the
    list was written before; else Canada went back to an earlier page."""
    p = _published(iso)
    if not p:
        return p is not None and time.time() - at < LIST_TTL
    return pub == p or pub > p and pub > listed()["generated"]


def as_of(iso, at, pub, wrote=""):
    """The day a copy speaks for ("2026-12-09"), or None when that is today.
    One that isn't current: the first of the day it was read (UTC), the day
    Canada had written the list it was read under (`wrote`: its files can have
    stood still since) and the day its page changed. One that is: the day it
    was last known to be, read or listed, once that is over a day ago
    (Canada isn't answering). Neither is later than a frozen list, nor
    earlier than the page's own date."""
    def day(t):
        return time.strftime("%Y-%m-%d", time.gmtime(t))
    if not current(iso, at, pub):
        days = [day(at), wrote, (_published(iso) or "")[:10]]
    else:
        seen = max(at, (in_hand() or (0,))[0])
        days = [day(seen)] if time.time() - seen > DAY else []
    first = min((d for d in days + [frozen()] if d), default=None)
    return first and max(first, pub[:10])


def age_days(day):
    """Days since `day` ("2026-12-09…"), by the UTC calendar."""
    return (datetime.date.fromisoformat(time.strftime("%Y-%m-%d", time.gmtime(time.time())))
            - datetime.date.fromisoformat(day[:10])).days


def frozen():
    """The day Canada last rewrote LIST, once that is over FROZEN_DAYS ago: what
    its files say is as of then, however lately they were read. Else None."""
    lst = listed()
    return lst["generated"][:10] if lst and FROZEN_DAYS is not None and age_days(lst["generated"]) > FROZEN_DAYS else None


# ---- the gate ----
def refusing():
    """True from a refusal until Canada has answered again."""
    return _gate["until"] is not None


def ask(url):
    """Canada's JSON at `url`: one try, or Shut without one. Raises what the
    try raised."""
    if not _line["on"]:
        return rates.fetch_json(url)
    with _lock:
        now = time.monotonic()
        if url != LIST:         # which only the line asks for, when it may (step)
            if refusing():
                raise Shut("Canada isn't being asked: it stopped answering")
            if now - _sent[0] < GAP and len(_sent) == READERS:
                raise Shut("%d requests to Canada in the last minute" % READERS)
        _sent.append(now)
    try:
        out = _boxed(lambda: rates.fetch_json(url, retries=1), BOX, "Canada")
    except BaseException as e:  # noqa: BLE001 - handed on
        _heard(url, now, e)
        raise
    _heard(url, now)
    return out


def _heard(url, sent, err=None):
    """What came of the request made at `sent`: the gate shuts, stays or opens."""
    code, line = getattr(err, "code", None), None
    answered = err is None or code in (404, 410)        # no such page is an answer too
    with _lock:
        if sent <= _gate["at"]:
            return                                      # asked before it shut: says nothing new
        _gate["bad"] = 0 if answered else _gate["bad"] + 1
        if code == 429 or (code is None and isinstance(err, OSError)) or _gate["bad"] >= BAD:
            hold, now = _gate["hold"], time.monotonic()
            _gate.update(at=now, until=now + hold, hold=min(2 * hold, SHUT_MAX), bad=0)
            line = "no answer for %s after %.0fs (%s: %s); asking for nothing for %d min" % (
                url.rsplit("/", 1)[1], now - sent, type(err).__name__, str(err)[:80], hold / 60)
        else:
            if refusing():
                line = "Canada answers again"
                _gate["until"] = None
            if answered:
                _gate["hold"] = SHUT
        _lock.notify_all()
    if line:
        print("[canada] " + line, flush=True)


# ---- the line ----
def want(iso):
    """A reader opened a country whose copy isn't current: its page goes first."""
    with _lock:
        if iso not in _wanted:
            _wanted[iso] = _line["look"] = True
            _lock.notify_all()


def _put_off(iso):
    """(when the line may ask for the page again, how long that wait is) for one
    that failed or lagged under the date the list has for it now, else (0, 0)."""
    p, when, wait = _later.get(iso, ("", 0, 0))
    return (when, wait) if p == _published(iso) else (0, 0)


def _slot(iso, now):
    """When `iso`'s turn in the safety net last came: a day in every NET_DAYS,
    its own by a stable hash (7 to 15 countries a day)."""
    n, day = int(hashlib.sha1(iso.encode()).hexdigest(), 16) % NET_DAYS, int(now // 86400)
    return (day - (day - n) % NET_DAYS) * 86400


def _due(iso, now):
    """2 when some keeper's copy of the page isn't current, 1 when only its turn
    in the net has come, else 0."""
    if unlisted(iso) or now < _put_off(iso)[0]:
        return 0
    have = [t.have(iso) for t in takers]
    if not all(current(iso, at, pub) for at, pub in have):
        return 2
    return 1 if min(at for at, _pub in have) < _slot(iso, now) else 0


def _next_page(now):
    """The country to read next, or None: one a reader opened, else (with
    sweep on, and a list) one whose page has changed, the highest levels
    first, those that failed or lagged after the rest, else one whose turn in
    the net has come."""
    with _lock:
        wanted = list(_wanted)
    for iso in wanted:
        if _due(iso, now) == 2:
            return iso
        _wanted.pop(iso, None)
    ranked = {iso: _due(iso, now) for iso in listed()["published"]} if _line["sweep"] and listed() else {}
    return max(ranked, key=lambda i: (ranked[i], -_put_off(i)[1])) if any(ranked.values()) else None      # the first of the highest


def read(iso):
    """Canada's page for `iso`, to everything that keeps something of it.
    Raises what went wrong; Shut when it wasn't asked for."""
    now, before, p = time.time(), _later.get(iso), _published(iso) or ""
    wait = min(2 * _put_off(iso)[1], LAG_MAX) or LAG
    _later[iso] = (_published(iso), now + wait, wait)       # a page that hangs every time must not come first again
    try:
        raw = ask(PAGE.format(iso=iso.lower()))
    except Shut:
        _later[iso] = before or ("", 0, 0)
        raise
    except Exception as e:
        if getattr(e, "code", None) not in (404, 410):
            raise
        raw = None                          # Canada has no page for it
    pub, errors = p if raw is None else page_date(raw), []
    if raw is not None and not pub:
        # Its file's date then: written since the list's date for the page, it
        # is that page; before it, an old one the list's date must not vouch for.
        w = written(raw)
        pub = p if p and w >= p else w
        print("[canada] %s: a page without a date; its file was written %s" % (iso, w or "no one says when"), flush=True)
    for t in takers:
        try:
            t.take(iso, raw, now, pub)
        except Exception as e:  # one keeper's trouble isn't the other's
            errors.append(e)
    if errors:
        raise errors[0]
    if current(iso, now, pub):
        _later.pop(iso, None)


def step():
    """One look at what there is to do, and one request at most. The seconds
    until there can be more."""
    recall()
    now, mono, hit = time.time(), time.monotonic(), in_hand()
    if hit and hit is not _line["said"]:
        _line["said"] = hit
        _landed(hit)
    if refusing() and mono < _gate["until"] and (hit or mono - _sent[-1] < SOONER):
        return min(_gate["until"] - mono, SOONER)
    if (_line["owe"] or refusing() or not hit or now - hit[0] >= LIST_TTL) and mono - _line["list"] >= SOONER:
        _line["list"], _line["owe"] = mono, True        # it failed: again in SOONER
        try:
            _read_list()
            _line["owe"] = False
        except Exception as e:
            print("[canada] page files' list: %s (%s); a copy in hand stays" % (type(e).__name__, str(e)[:120]), flush=True)
        return 1.0
    if mono - _sent[-1] < GAP:
        return GAP - (mono - _sent[-1])
    iso = _next_page(now)
    if not iso:
        return SOONER
    try:
        read(iso)
    except Shut:
        pass
    except Exception as e:
        print("[canada] %s: %s (%s); the copy kept stays" % (iso, type(e).__name__, str(e)[:120]), flush=True)
    return GAP


def _landed(hit):
    """One log line for a list newly in hand: a fetch, or storage's after a boot."""
    lst = listed()
    old = [i for i, p in lst["published"].items() if p and not all(current(i, *t.have(i)) for t in takers)]
    print("[canada] page files' list of %s UTC: Canada generated it %s (Ottawa), %d days ago; %d of %d countries have changed since our copies%s" % (
        time.strftime("%Y-%m-%d %H:%M", time.gmtime(hit[0])), lst["generated"], age_days(lst["generated"]), len(old),
        len(lst["published"]), " (%s%s)" % (" ".join(old[:20]), " …" if len(old) > 20 else "") if old else ""), flush=True)


def start(sweep, delay=10.0):
    """Turn the gate on, and the line `delay` seconds later (after the first
    health checks). Without `sweep` the line reads only what readers open: a
    laptop shouldn't go through Canada's pages by accident."""
    _line.update(on=True, sweep=sweep)

    def loop():
        time.sleep(delay)
        while True:
            _line["look"] = False
            try:
                pause = step()
            except Exception as e:          # the line must outlive any one bad step
                print("[canada] %s: %s" % (type(e).__name__, e), flush=True)
                pause = GAP
            with _lock:
                if not _line["look"]:       # one wanted while it looked: look again
                    _lock.wait(max(1.0, pause))
    threading.Thread(target=loop, daemon=True, name="canada").start()
