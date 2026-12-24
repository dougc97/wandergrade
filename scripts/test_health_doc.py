"""Exercise the /health.json document rules — fxtracker/health.py (the
committed file and the stored copy, the code tag on that, a page Canada changed,
West Nile's week, the refresher's env) and fxtracker/build_health.py (Palestine's
shared copy, the early outage, the West Nile merge, a run by hand) — on synthetic
Canada pages and a fake West Nile module, against scripts/mock_upstash.py, so
nothing leaves this machine. When Canada is asked: scripts/test_canada_line.py.

    python3 scripts/test_health_doc.py
    (the mock is started in-process on MOCK_UPSTASH_PORT, default 8951; if
     something already listens there it is used as the mock instead)
"""
import contextlib, io, itertools, json, os, shutil, sys, tempfile, threading, time, types, urllib.error
from http.server import HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER", "HEALTH_REFRESH", "HEALTH_REFRESH_DELAY"):
    os.environ.pop(k, None)     # never the real store, never a real refresher

import fxtracker
from fxtracker import accounts, rates, build_health as B, health as HL


def _no_network(*a, **k):
    raise RuntimeError("test tried the network")


rates.fetch_json = _no_network  # every page below comes from a temp mirror

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
TMP = tempfile.mkdtemp(prefix="wg-health-test-")


# --- synthetic Canada pages -------------------------------------------------------
def page(name, slug, head="Exercise a high degree of caution", reason="crime", extra=""):
    health = ('<h3>Diseases</h3><details><summary>Dengue</summary>'
              '<p>In %s, dengue is a risk to travellers.</p></details>' % name)
    adv = ('<div class="AdvisoryContainer HighDegree"><h3>%s - %s</h3><p>%s in %s due to %s.</p></div>'
           % (name.upper(), head.upper(), head, name, reason)) + extra
    return {"data": {"eng": {"name": name, "url-slug": slug, "health": health, "advisories": adv}}}


ISRAEL = page("Israel and Palestine", "israel-and-palestine")
ISRAEL["data"]["eng"]["advisories"] = (
    '<div class="AdvisoryContainer AvoidNonEssential"><h3>ISRAEL - AVOID NON-ESSENTIAL TRAVEL</h3>'
    '<p>Avoid non-essential travel to Israel due to the volatile security situation in the region.</p></div>'
    '<div class="AdvisoryContainer AvoidAll"><h3>PALESTINE - AVOID ALL TRAVEL</h3>'
    '<p>Avoid all travel to Palestine due to the ongoing military activities.</p></div>')
FILLER = ["%s%s" % p for p in itertools.product("ABCDEFGHJK", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
          if "%s%s" % p not in ("IL", "PS", "MX")][:160]


def mirror(name, pages, date="2026-09-20"):
    """A --dir mirror: index.json (mtime = `date`, which build() dates the
    document by) plus one cta-xx.json per page."""
    d = os.path.join(TMP, name)
    os.makedirs(d)
    for iso, pg in pages.items():
        with open(os.path.join(d, "cta-%s.json" % iso.lower()), "w") as f:
            json.dump(pg, f)
    with open(os.path.join(d, "index.json"), "w") as f:
        json.dump({"data": {iso: {} for iso in pages}}, f)
    t = time.mktime(time.strptime(date + " 12", "%Y-%m-%d %H"))
    os.utime(os.path.join(d, "index.json"), (t, t))
    return d


base = {iso: page("Land " + iso, "land-" + iso.lower()) for iso in FILLER}
base["IL"] = ISRAEL
base["MX"] = page("Mexico", "mexico", reason="high levels of criminal activity and kidnapping")
MIR = mirror("no-ps", base)
MIR_PS = mirror("own-ps", dict(base, PS=page("Palestine", "palestine", reason="crime")), "2026-10-02")


# --- S2: Palestine's shared copy never overwrites a real PS page ---------------------
print("Palestine (S2):")
doc, failed = B.build(local_dir=MIR)
ps = doc["c"]["PS"]
results.append(ok(ps.get("v") == "Israel and Palestine" and ps.get("s") == "israel-and-palestine"
                  and ps.get("rq", "").startswith("Avoid all travel to Palestine") and not failed,
                  "no PS page: PS is the Israel-and-Palestine copy with Palestine's own block"))
shared_c = doc["c"]

doc, _ = B.build(local_dir=MIR_PS)
ps = doc["c"]["PS"]
results.append(ok("v" not in ps and ps.get("s") == "palestine" and ps.get("r") == ["Crime"],
                  "Canada's own PS page wins over the copy (full run)"))
own_c = doc["c"]

doc, _ = B.build(prev={"c": own_c}, only={"IL"}, local_dir=MIR_PS)
results.append(ok(doc["c"]["PS"] == own_c["PS"], "only=IL keeps last run's own PS row (no 'v')"))

stale = json.loads(json.dumps(shared_c))
stale["PS"]["rq"] = "stale"
doc, _ = B.build(prev={"c": stale}, only={"IL"}, local_dir=MIR)
results.append(ok(doc["c"]["PS"].get("v") and doc["c"]["PS"]["rq"].startswith("Avoid all travel"),
                  "only=IL refreshes last run's shared copy from the Israel page"))
stale_il = json.loads(json.dumps(stale))
doc, _ = B.build(prev={"c": stale_il}, only={"MX"}, local_dir=MIR)
results.append(ok(doc["c"]["PS"]["rq"] == "stale", "only=MX (host not loaded) keeps last run's copy"))

real_load = B._load


def failing(isos):
    def load(iso, local_dir):
        if iso in isos:
            raise OSError("page down")
        return real_load(iso, local_dir)
    return load


B._load = failing({"PS"})
doc, failed = B.build(prev={"c": own_c}, local_dir=MIR_PS)
B._load = real_load
results.append(ok(doc["c"]["PS"] == own_c["PS"] and len(failed) == 1,
                  "a failed PS page keeps its own last row, not Israel's copy"))

doc, _ = B.build(prev={"c": shared_c}, only={"PS"}, local_dir=MIR_PS)
results.append(ok(doc["c"]["PS"].get("s") == "palestine" and "v" not in doc["c"]["PS"],
                  "only=PS with its own page: the page's row"))

# --- S4: the outage is declared at the 4th failure in a row, or the 6th in all ----------
print("Outage (S4):")
calls = []


def down(every):
    """Every `every`th page fails, from the first."""
    calls.clear()

    def load(iso, local_dir):
        calls.append(iso)
        if (len(calls) - 1) % every == 0:
            raise OSError("timed out")
        return real_load(iso, local_dir)
    return load


for every, want, why in ((1, B.GIVE_UP, "every page down: 4 in a row"), (2, 2 * B.MAX_FAILED + 1, "every other page down: the 6th")):
    B._load = down(every)
    try:
        B.build(prev={"c": own_c}, local_dir=MIR)
        results.append(ok(False, "%s raised nothing" % why))
    except B.Outage as e:
        results.append(ok(len(calls) == want, "Outage raised after %d pages, not %d (%s: %s)" % (len(calls), len(base), why, e)))
SOME = FILLER[:3] + FILLER[4:6]
B._load = failing(set(SOME))
doc, failed = B.build(prev={"c": own_c}, local_dir=MIR)
B._load = real_load
results.append(ok(len(failed) == 5 and all(doc["c"][i] == own_c[i] for i in SOME),
                  "5 failures, 3 in a row: built, and those pages keep their last rows"))

# --- S8: a partial run keeps the document's date ------------------------------------------
print("Partial runs (S8):")
doc, _ = B.build(prev={"c": own_c, "built": "2026-09-01"}, only={"MX"}, local_dir=MIR)
results.append(ok(doc["built"] == "2026-09-01", "only=MX keeps the document's date (2026-09-01), not the mirror's date"))
doc, _ = B.build(prev={"c": own_c, "built": "2026-09-01"}, local_dir=MIR)
results.append(ok(doc["built"] == "2026-09-20", "a full run is dated by its own read (2026-09-20)"))


# --- West Nile merge ----------------------------------------------------------------------
print("West Nile merge:")
NOTE_ALL, NOTE_NO_CDC, NOTE_NO_ECDC = "both", "ecdc only", "cdc only"
NOTES = {frozenset(["ECDC", "CDC"]): NOTE_ALL, frozenset(["ECDC"]): NOTE_NO_CDC,
         frozenset(["CDC"]): NOTE_NO_ECDC}


def W(built, ecdc=None, cdc=None, season="2026"):
    """A w as westnile.build makes it: ecdc/cdc = (when-phrase, {ISO: n})."""
    c, src = {}, []
    if ecdc is not None:
        src.append("ECDC")
        for iso, n in ecdc[1].items():
            c[iso] = {"a": ["Area %s" % iso], "t": "ECDC: %d locally acquired human cases in 1 area %s" % (n, ecdc[0])}
    if cdc is not None:
        src.append("CDC")
        for iso, n in cdc[1].items():
            c.setdefault(iso, {"t": "CDC: %d human disease cases reported from 1 state %s" % (n, cdc[0])})
    return {"source": " · ".join(src), "url": "https://ecdc" if ecdc is not None else "https://cdc",
            "season": season, "built": built,
            "note": NOTES[frozenset(src)], "c": dict(sorted(c.items()))}


log = []
L = log.append
old = W("2026-09-28", ("in 2026 so far (as of 24 Sep)", {"IT": 600, "GR": 330}),
        ("in 2026 so far (as of 22 Sep)", {"US": 900}))
arch = W("2026-10-05", ("in 2026 so far (as of 10 Sep)", {"IT": 590, "GR": 319}),
         ("in 2026 so far (as of 29 Sep)", {"US": 987, "PR": 2}))
m = B.merge_w(arch, old, NOTES, L)
results.append(ok(m["c"]["IT"]["t"].endswith("(as of 24 Sep)") and m["c"]["GR"] == old["c"]["GR"],
                  "an archive ECDC older than the served one (10 Sep < 24 Sep): the served ECDC stays"))
results.append(ok(m["c"]["US"]["t"].startswith("CDC: 987") and "PR" in m["c"],
                  "...while this build's newer CDC (29 Sep) replaces the old"))
results.append(ok(m["source"] == "ECDC · CDC" and m["note"] == NOTE_ALL and m["url"] == "https://ecdc"
                  and m["built"] == "2026-10-05" and m["season"] == "2026",
                  "...source, note, url, season, built all consistent"))
results.append(ok(any("kept ECDC" in x and "2026-09-24" in x for x in log), "...and the log says so"))

live = W("2026-10-05", ("in 2026 so far (as of 1 Oct)", {"IT": 640}), ("in 2026 so far (as of 29 Sep)", {"US": 987}))
results.append(ok(B.merge_w(live, old, NOTES, L) is live, "newer on both agencies: the new w as is"))
results.append(ok(B.merge_w(None, old, NOTES, L) is old, "nothing new (both agencies failed): the old w"))
results.append(ok(B.merge_w(live, None, NOTES, L) is live and B.merge_w(None, None, NOTES, L) is None,
                  "no old w: the new one (or none)"))

cdc_only = W("2026-10-05", cdc=("in 2026 so far (as of 29 Sep)", {"US": 987}))
m = B.merge_w(cdc_only, old, NOTES, L)
results.append(ok(m["c"]["IT"] == old["c"]["IT"] and m["c"]["US"]["t"].startswith("CDC: 987")
                  and m["source"] == "ECDC · CDC" and m["note"] == NOTE_ALL,
                  "ECDC unread this build: last w's ECDC entries kept, note for both agencies"))

old25 = W("2026-01-10", ("in the 2025 season", {"IT": 800}), ("in the 2025 season", {"US": 2000}), season="2025")
m = B.merge_w(cdc_only, old25, NOTES, L)
results.append(ok(m is cdc_only and "IT" not in m["c"],
                  "ECDC unread, last w's ECDC from an earlier season (2025): dropped, not shown beside 2026"))

empty_ecdc = W("2026-10-05", ("", {}), ("in 2026 so far (as of 29 Sep)", {"US": 987}))
results.append(ok(B.merge_w(empty_ecdc, old, NOTES, L) is empty_ecdc,
                  "ECDC read with no entries is an answer: the old ECDC entries go"))

pre = W("2026-10-05", ("in the 2025 season", {"IT": 800}), ("in 2026 so far (as of 1 Oct)", {"US": 1003}))
m = B.merge_w(pre, old, NOTES, L)
results.append(ok(m["c"]["IT"] == old["c"]["IT"] and m["c"]["US"] == pre["c"]["US"],
                  "an ECDC copy from an earlier season (2025 vs 2026) never replaces this season's"))

same = W("2026-10-01", ("in the 2026 season", {"IT": 700}), None)
older_build = W("2026-09-01", ("in the 2026 season", {"IT": 500}), None)
results.append(ok(B.merge_w(older_build, same, NOTES, L) is same,
                  "no as-of on either side: the later build wins (2026-10-01 over 2026-09-01)"))

e_only = W("2026-09-28", ("in 2026 so far (as of 24 Sep)", {"IT": 600}))
m = B.merge_w(cdc_only, e_only, NOTES, L)
results.append(ok(m["source"] == "ECDC · CDC" and m["note"] == NOTE_ALL and set(m["c"]) == {"IT", "US"},
                  "a mix neither w had (old ECDC only + new CDC only): the both-agencies note"))
odd = {"source": "ECDC", "season": "2026", "built": "2026-10-05",
       "c": {"IT": {"t": "ECDC: 650 cases in 2026 so far (as of 1 Oct)"}, "XX": {"a": ["?"]}}}
m = B.merge_w(odd, old, NOTES, L)
results.append(ok(m["c"]["IT"] is odd["c"]["IT"] and "XX" in m["c"] and m["c"]["US"] == old["c"]["US"],
                  "an entry with no agency prefix rides with the new w; no crash"))
results.append(ok(B.merge_w({"c": "bad"}, old, NOTES, L) is old and B.merge_w(live, {"w": 1}, NOTES, L) is live,
                  "a malformed w on either side is ignored"))

# with_westnile: the module is optional, its info is logged, failures keep the old w.
print("with_westnile:")
fake = types.ModuleType("fxtracker.westnile")
fake.NOTE_ALL, fake.NOTE_NO_CDC, fake.NOTE_NO_ECDC = NOTE_ALL, NOTE_NO_CDC, NOTE_NO_ECDC
fake.calls = 0
fake.result = arch
fake.info = {"ecdc": "archive", "ecdc_errors": ["live: timed out"], "cdc": "live"}


def fake_get(built=None, info=None, ecdc=True, cdc=True):
    fake.calls += 1
    if isinstance(fake.result, Exception):
        raise fake.result
    if info is not None:
        info.update(fake.info)
    return fake.result


fake.get = fake_get


@contextlib.contextmanager
def westnile(module):
    """`module` as fxtracker.westnile (None: the module isn't deployed)."""
    had = sys.modules.get("fxtracker.westnile", "absent")
    sys.modules["fxtracker.westnile"] = module
    if module is not None:
        fxtracker.westnile = module
    try:
        yield
    finally:
        if had == "absent":
            sys.modules.pop("fxtracker.westnile", None)
        else:
            sys.modules["fxtracker.westnile"] = had
        if hasattr(fxtracker, "westnile"):
            del fxtracker.westnile


log.clear()
with westnile(fake):
    d = B.with_westnile({"built": "2026-10-05", "c": {}}, {"w": old}, L)
results.append(ok(d["w"]["c"]["IT"] == old["c"]["IT"] and d["w"]["c"]["US"]["t"].startswith("CDC: 987"),
                  "with_westnile merges with the last document's w"))
results.append(ok(any("ECDC from the Internet Archive" in x and "CDC live" in x and "timed out" in x for x in log),
                  "...and logs ECDC's route (archive, with the live error) and CDC's"))
log.clear()
fake.result = RuntimeError("boom")
with westnile(fake):
    d = B.with_westnile({"built": "2026-10-05", "c": {}}, {"w": old}, L)
results.append(ok(d.get("w") is old and any("not refreshed: boom" in x for x in log),
                  "get() raising: the last w stays"))
fake.result = arch
# get() always takes info= now (the TypeError fallback re-ran a whole fetch
# whenever get() itself raised a TypeError): an old-style get() is a failed
# refresh that keeps the last w, not a second request.
with westnile(types.SimpleNamespace(get=lambda: live)):
    d = B.with_westnile({"built": "2026-10-05", "c": {}}, {"w": old}, L)
results.append(ok(d.get("w") is old, "a get() without info= is a failed refresh: the last w stays"))
with westnile(None):
    d = B.with_westnile({"built": "2026-10-05", "c": {}}, {"w": old}, L)
results.append(ok("w" not in d, "module not deployed: no w (the off switch)"))


# --- health.py against the mock store -------------------------------------------------------
port = int(os.environ.get("MOCK_UPSTASH_PORT", "8951"))
try:
    import mock_upstash
    srv = HTTPServer(("127.0.0.1", port), mock_upstash.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("mock Upstash started on", port)
except OSError:
    print("mock Upstash already listening on", port)
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:%d" % port
os.environ["UPSTASH_REDIS_REST_TOKEN"] = "mock"
accounts._kv_del(HL.KEY)
results.append(ok(accounts.storage_configured(), "storage configured -> mock Upstash"))

STATIC = os.path.join(TMP, "health.json")
real_out = B.OUT
B.OUT = STATIC                  # never the committed file
static_doc, _ = B.build(local_dir=MIR)
static_doc["w"] = W("2026-09-20", ("in 2026 so far (as of 10 Sep)", {"IT": 500}), ("in 2026 so far (as of 8 Sep)", {"US": 700}))
with open(STATIC, "w") as f:
    json.dump(static_doc, f)
SERVED = {k: v for k, v in static_doc.items() if k != "pages"}


def restart(env=None, keep=False):
    """A server just started, with this in storage."""
    HL._now.update(doc=None, pub={}, read={}, west=0.0, recalled=False)
    if not keep:
        accounts._kv_del(HL.KEY)
    if env is not None:
        accounts._kv_set(HL.KEY, json.dumps(env))
    return quiet(HL.recall)[1]


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


NOW = time.time()
newer = dict(static_doc["c"], MX={"h": ["Zika"], "s": "mexico"})
env = {"code": HL.CODE, "doc": dict(SERVED, built="2026-10-01", c=newer), "west": 0.0,
       "pub": {"MX": "2026-09-30 09:00"}, "read": {"MX": NOW - 5}}

print("Code tag (S1):")
out = restart({"built": "2099-01-01", "c": newer})
results.append(ok(HL.get_doc() == SERVED and "other code" in out, "a bare stored document (from before the tag) is ignored, and the log says so"))
out = restart(dict(env, code="0123456789"))
results.append(ok(HL.get_doc() == SERVED and "0123456789" in out, "a copy stored by other code is ignored: the newer deploy's file is served"))
restart(env)
results.append(ok(HL.get_doc() == dict(SERVED, built="2026-10-01", c=newer) and HL.have("MX") == (NOW - 5, "2026-09-30 09:00")
                  and HL.have("IL")[0] == HL._epoch("2026-09-20"), "one stored by this code: the rows read later than the file's, and its date"))
restart(dict(env, read={"MX": 5.0}))
results.append(ok(HL.get_doc()["c"] == SERVED["c"], "a row read before the file's stays the file's"))
ps = dict(newer["PS"], h=["Zika"])
restart(dict(env, doc=dict(env["doc"], c=dict(newer, PS=ps)), read={"IL": NOW - 5}, pub={"IL": "2026-09-30 09:00"}))
results.append(ok(HL.get_doc()["c"]["PS"] == ps, "Palestine's row comes with Israel's, whose page it is on"))
stored_w = dict(SERVED["w"], built="2026-09-27", c={})
restart(dict(env, doc=dict(env["doc"], w=stored_w)))
results.append(ok(HL.get_doc()["w"] == stored_w, "the later West Nile of the two"))
accounts._kv_set(HL.KEY, "{")
results.append(ok("unreadable" in restart(keep=True) and HL.get_doc() == SERVED and not HL._now["recalled"], "an unreadable stored copy: the file's"))
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:9"
out = restart(env=None, keep=True)
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:%d" % port
accounts._kv_set(HL.KEY, json.dumps(env))
quiet(HL.recall)
results.append(ok("unreadable" in out and HL.get_doc()["c"] == newer, "storage unreachable: the file's, until it answers"))

# CODE follows the code: a new parser, label rule or West Nile module changes it.
fake_pkg = os.path.join(TMP, "pkg")
os.makedirs(fake_pkg)
for name in ("build_health.py", "advisories.py", "westnile.py"):
    shutil.copy(os.path.join(os.path.dirname(HERE), "fxtracker", name), fake_pkg)
real_here = HL.HERE
HL.HERE = fake_pkg
c1 = HL._code()
with open(os.path.join(fake_pkg, "westnile.py"), "a") as f:
    f.write("# changes\n")
c2 = HL._code()
with open(os.path.join(fake_pkg, "advisories.py"), "a") as f:
    f.write("# a label rule changes\n")
c3 = HL._code()
HL.HERE = real_here
results.append(ok(c1 == HL.CODE and len({c1, c2, c3}) == 3, "CODE changes with westnile.py and with advisories.py (the r labels)"))

print("A page Canada changed (fxtracker/canada.py hands it over):")
restart()
before, bytes_before = HL.get_doc(), HL.get_json_bytes()
HL.take("MX", base["MX"], NOW, "2026-09-20 10:00")
results.append(ok(HL.get_doc() is before and HL.get_json_bytes() is bytes_before and HL.have("MX") == (NOW, "2026-09-20 10:00"),
                  "the same page again: the same document, the same object, and when it was read is kept"))
HL.take("PS", page("Palestine", "palestine", reason="crime"), NOW, "2026-10-02 10:00")
env2 = json.loads(accounts._kv_get(HL.KEY))
results.append(ok(HL.get_doc()["c"]["PS"].get("s") == "palestine" and before["c"]["PS"].get("v") and HL.get_doc() is not before
                  and env2["code"] == HL.CODE and env2["doc"] == HL.get_doc() and env2["read"]["PS"] == NOW and env2["pub"]["PS"] == "2026-10-02 10:00",
                  "a changed one: a new document, stored with what was read and when"))
HL.take("IL", ISRAEL, NOW, "2026-10-02 10:00")
results.append(ok(HL.get_doc()["c"]["PS"].get("s") == "palestine", "Israel's page doesn't replace Palestine's own"))
served = json.loads(HL.get_json_bytes())
results.append(ok(set(served) == {"built", "source", "url", "c", "w"}, "the served document's shape is unchanged (no code, no page dates)"))
restart(keep=True)
results.append(ok(HL.get_doc() == served, "a restart has it back"))
same = HL.get_doc()
bare = page("Mexico", "mexico")
bare["data"]["eng"]["health"] = ""
for bad in (None, bare, {}, {"data": {}}, {"data": {"eng": {}}}):
    try:
        HL.take("MX", bad, NOW + 2, "2026-10-03 10:00")
        results.append(ok(False, "a reply that is no page raised nothing"))
    except ValueError:
        pass
results.append(ok(HL.get_doc() is same and HL.have("MX") == (NOW, "2026-09-20 10:00"),
                  "no page (404), one without health advice, or a reply that isn't one: the row stays, of the day it was"))
HL.take("QQ", bare, NOW + 3, "2026-10-03 10:00")
HL.take("QX", None, NOW + 3, "2026-10-03 10:00")
results.append(ok(HL.get_doc() is same and HL.have("QQ")[0] == HL.have("QX")[0] == NOW + 3, "... a country without a row has none to lose"))

print("West Nile, weekly:")
restart()
fake.calls, fake.result = 0, arch
HL._now["west"] = NOW - 6 * 86400
with westnile(fake):
    r, _ = quiet(HL.refresh_westnile)
    results.append(ok(r is False and fake.calls == 0, "tried 6 days ago: not yet"))
    HL._now["west"] = NOW - 8 * 86400
    r, out = quiet(HL.refresh_westnile)
    results.append(ok(r and fake.calls == 1 and "Internet Archive" in out and HL.get_doc()["c"] == SERVED["c"] and HL.get_doc()["built"] == SERVED["built"],
                      "8 days ago: ECDC and CDC are read once, the log names ECDC's route, Canada's rows and their date stay"))
    r, _ = quiet(HL.refresh_westnile)
    results.append(ok(r is False and fake.calls == 1 and json.loads(accounts._kv_get(HL.KEY))["west"] > NOW - 60, "... and not again until next week, a restart included"))
    restart(dict(env, doc=dict(env["doc"], w=old)))
    r, _ = quiet(HL.refresh_westnile, force=True)
w = HL.get_doc()["w"]
results.append(ok(r and w["c"]["IT"] == old["c"]["IT"] and w["c"]["US"]["t"].startswith("CDC: 987"),
                  "ECDC from the archive (10 Sep) doesn't replace the served 24 Sep; CDC updates"))
results.append(ok(json.loads(accounts._kv_get(HL.KEY))["doc"]["w"] == w, "...and that merged w is what's stored"))

print("Refresher env (S7):")
ran = []
real_refresh, real_every = HL.refresh_westnile, HL.CHECK_EVERY
HL.refresh_westnile, HL.CHECK_EVERY = (lambda force=False: ran.append(force)), 0.05
results.append(ok(quiet(HL.start_refresher)[0] is False, "off Render nothing starts"))
os.environ.update(HEALTH_REFRESH="1", HEALTH_REFRESH_DELAY="0")
started, out = quiet(HL.start_refresher)
t0 = time.time()
while len(ran) < 3 and time.time() - t0 < 5:
    time.sleep(0.02)
results.append(ok(started and len(ran) >= 3, "HEALTH_REFRESH=1: it checks now and then"))
HL.CHECK_EVERY = 86400
real_boot = HL.BOOT_DELAY
HL.BOOT_DELAY = 86400           # these threads must never reach a real check
for bad in ("90s", "inf", "-5"):
    os.environ["HEALTH_REFRESH_DELAY"] = bad
    try:
        started, out = quiet(HL.start_refresher)
        results.append(ok(started and "isn't a delay" in out and "first check in 86400s" in out,
                          "HEALTH_REFRESH_DELAY=%r: falls back to the boot delay, server boots" % bad))
    except Exception as e:
        results.append(ok(False, "HEALTH_REFRESH_DELAY=%r raised %r" % (bad, e)))
os.environ.pop("HEALTH_REFRESH_DELAY")
os.environ.pop("HEALTH_REFRESH")

print("By hand (python3 -m fxtracker.build_health):")


class Clock:
    """A clock nobody waits for: sleeping moves it."""
    t = 1000.0
    monotonic = lambda self: self.t
    __getattr__ = lambda self, name: getattr(time, name)

    def sleep(self, s):
        self.t += s


CLOCK, asked = Clock(), []
index = {"metadata": {"generated": {"date": "2026-10-04 12:40:17"}}, "data": {iso: {} for iso in base}}


def by_hand(argv, bad=None, took=1.0):
    """(exit words or None, output, the file) of one run; `bad` (iso, n asked) says which requests get no answer."""
    asked.clear()

    def fetch(url, retries=3):
        iso = "index" if url == B.INDEX else url[-7:-5].upper()
        asked.append((iso, CLOCK.t, retries))
        if bad and bad(iso, len(asked)):
            CLOCK.t += 20
            raise urllib.error.URLError(TimeoutError("timed out"))
        CLOCK.t += took
        return index if iso == "index" else dict(base[iso], data={"eng": dict(base[iso]["data"]["eng"], **{"friendly-date": "October 1, 2026 09:30 EDT"})})
    rates.fetch_json, B.time = fetch, CLOCK
    code = None
    try:
        _, out = quiet(B.main, argv)
    except SystemExit as e:
        code, out = str(e.code), ""
    finally:
        rates.fetch_json, B.time = _no_network, time
    with open(STATIC, encoding="utf-8") as f:
        return code, out, json.load(f)


fake.result = None
with westnile(fake):
    code, out, new = by_hand([])
gaps = {round(b[1] - a[1], 3) for a, b in zip(asked, asked[1:])}
results.append(ok(not code and gaps == {6.0} and {a[2] for a in asked} == {1} and new["c"] == static_doc["c"] and "20 minutes" in out,
                  "every page, 5 s from an answer to the next request, one try each"))
results.append(ok(new["built"] == "2026-10-04" and new["pages"]["read"] == time.strftime("%Y-%m-%d") and new["pages"]["pub"]["MX"] == "2026-10-01 09:30"
                  and len(new["pages"]["pub"]) == len(base) and new["w"] == static_doc["w"],
                  "dated by the day Canada wrote its list, with each page's own date"))
code, _, kept = by_hand([], lambda iso, n: n > 30)
results.append(ok(code and "4 in a row" in code and len(asked) == 34 and kept == new, "Canada gone: 4 more requests, a non-zero exit, the file as it was"))
code, _, kept = by_hand([], lambda iso, n: True)
results.append(ok(code and "index didn't load" in code and len(asked) == 1 and kept == new, "no index: the same, after one request"))
index["metadata"]["generated"]["date"] = "2026-10-09 12:40:17"
code, _, some = by_hand(["AA", "AB"])
results.append(ok([a[0] for a in asked] == ["index", "AA", "AB"] and some == new, "a few countries by name: only their pages, and the file keeps its dates"))

B.OUT = real_out
shutil.rmtree(TMP, ignore_errors=True)
print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
