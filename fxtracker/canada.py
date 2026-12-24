"""Everything the server asks Canada for: one list, one page per country, and
the one gate both go through.

The list (LIST: every country's level, 190 KB) says when each country's page
was last published. The page (PAGE) carries that same date, so a copy of it
is Canada's current one for as long as the list names no later date
(current), and only a page the list says has changed is asked for again.

Why (Render's log of 2026-12-17 to 24): Canada's host stops taking an
address's connections when it asks too much. The weekly health refresh, half
a second a page, was cut off four times a day; on Dec 23 so was a queue of
pages 5 s apart, at about the 13th. It then answers nothing for anything
from minutes to many hours, whether asked meanwhile or not. So:

  * the line (step, on a thread of its own: start) makes at most one request
    a GAP: the list every LIST_TTL, and first thing after a boot or a
    refusal; else one page: a country a reader opened (want), then the pages
    the list says have changed, the highest levels first, then the safety
    net, every page re-read once in NET_DAYS even so, in case one ever
    changes without its date;
  * no answer, or a 429, shuts the gate to every request for SHUT, twice as
    long each time up to SHUT_MAX (_heard); the list then goes first;
  * a page read goes to everything that keeps something of it (takers): the
    notes (watchouts.take) and its row of /health.json (health.take).

No reader waits for the line. The only requests out of turn are for what
there is no copy of at all: a country's page (watchouts.lookup), READERS a
minute at most, and the list (server.py _adv_compute_once), SOONER apart
while the gate is shut.

Off until server.main() calls start(): the tools, the tests and the
newsletter build ask as they always did, and have no list in hand.
"""

import collections
import datetime
import hashlib
import re
import threading
import time

from . import rates
from .advmemory import _boxed

LIST = "https://data.international.gc.ca/travel-voyage/index-alpha-eng.json"
PAGE = "https://data.international.gc.ca/travel-voyage/cta-cap-{iso}.json"

GAP = 60.0               # seconds between two requests of the line: a guess with a wide margin (12 a
                         # minute was refused, and the week's work is some 15 pages a day)
READERS = 4              # requests in any GAP at which a reader's page waits its turn in the line instead
SHUT, SHUT_MAX = 1800.0, 6 * 3600.0     # seconds the gate stays shut: the first time, and at most
BAD = 4                  # other failures in a row (a 5xx, a page that isn't JSON) that shut it too
SOONER = 600.0           # seconds between two tries of the list while there is no copy of it at all, shut or not
LIST_TTL = 6 * 3600      # server.ADV_TTL
LAG = 3600               # seconds until the line asks again for a page that failed or was older than the list says
                         # (Canada writes its files every 20 minutes, a changed page mostly within 21 of its date,
                         # one in 170 over 40) ...
LAG_MAX = 86400          # ... twice as long each time up to this: 60 files that stay behind took every minute there is
DAY = 86400
NET_DAYS = 21
FROZEN_DAYS = 7          # a list Canada hasn't rewritten for longer dates everything read under it (frozen);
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
_refresh = None          # () fetches the list into the server's cache
_in_hand = None          # () -> (when it was fetched, server.py's copy of the list) or None
_known = (None, None)    # (that entry, what listed() reads in it)


class Shut(RuntimeError):
    """Canada wasn't asked: the gate is shut, or enough was asked this minute."""


# ---- what the list says ----
def in_hand():
    """(when it was fetched, the list as server.py has it), or None."""
    return _in_hand() if _in_hand else None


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


def written(raw):
    """When Canada wrote the file it sent, a page or the list ("2026-12-09 12:40",
    Ottawa's time as in stamp), or ""."""
    meta = raw.get("metadata") if isinstance(raw, dict) else None
    at = meta.get("generated") if isinstance(meta, dict) else None
    at = at.get("date") if isinstance(at, dict) else None
    return at[:16] if isinstance(at, str) and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d", at) else ""


def listed():
    """{"generated": "2026-12-09 12:40", "published": {ISO: "2026-12-01 06:46"},
    the highest levels first} from the list in hand (fetched, or remembered by
    storage: advmemory), or None: no list, or one without a date in it. One
    stored before it kept these has each row's day, and the newest of them
    for its own. A row without a date has ""."""
    global _known
    hit, known = in_hand(), _known
    if hit is not known[0]:
        p = hit[1] if hit else {}
        dates = p.get("published") or {i["iso"]: i.get("updated") or "" for i in p.get("items") or ()
                                       if i.get("iso") and not i.get("via")}
        newest = max(dates.values(), default="")
        known = _known = (hit, {"generated": p.get("generated") or newest, "published": dates} if newest else None)
    return known[1]


def _published(iso):
    """When the list says `iso`'s page was last published: "" when nothing
    says, None when the list has no such country (so it has no page)."""
    lst = listed()
    return lst["published"].get(iso) if lst else ""


def countries():
    """The countries Canada's list in hand has (none without one)."""
    return set((listed() or {"published": ()})["published"])


def unlisted(iso):
    """True when Canada's list is in hand and has no such country."""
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
    return pub[:len(p)] == p or pub > p and pub > listed()["generated"]     # a list from before `published` has days only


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
    """The day Canada last rewrote its list, once that is over FROZEN_DAYS ago: what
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
        if refusing():
            if url != LIST or (now < _gate["until"] and (in_hand() or now - _sent[-1] < SOONER)):
                raise Shut("Canada isn't being asked: it stopped answering")
        elif url != LIST and now - _sent[0] < GAP and len(_sent) == READERS:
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
    for t in takers:
        t.recall()                          # what storage has, before Canada is asked
    now, mono, hit = time.time(), time.monotonic(), in_hand()
    if hit is not _line["said"]:
        _line["said"] = hit
        _landed(hit)
    if refusing() and mono < _gate["until"] and (hit or mono - _sent[-1] < SOONER):
        return min(_gate["until"] - mono, SOONER)
    if (_line["owe"] or refusing() or not hit or now - hit[0] >= LIST_TTL) and mono - _line["list"] >= SOONER:
        _line["list"] = mono
        _refresh()
        _line["owe"] = in_hand() is hit     # it failed: again in SOONER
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
    if not lst:
        return
    old = [i for i, p in lst["published"].items() if p and not all(current(i, *t.have(i)) for t in takers)]
    print("[canada] list of %s UTC: Canada generated it %s (Ottawa), %d days ago; %d of %d countries have changed since our copies%s" % (
        time.strftime("%Y-%m-%d %H:%M", time.gmtime(hit[0])), lst["generated"], age_days(lst["generated"]), len(old),
        len(lst["published"]), " (%s%s)" % (" ".join(old[:20]), " …" if len(old) > 20 else "") if old else ""), flush=True)


def start(hand, refresh, sweep, delay=10.0):
    """Turn the gate on, and the line `delay` seconds later (after the first
    health checks). `hand` () -> the server's (fetched at, list) or None;
    `refresh` () fetches it. Without `sweep` the line reads only what readers
    open: a laptop shouldn't go through Canada's pages by accident."""
    global _in_hand, _refresh
    _in_hand, _refresh = hand, refresh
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
