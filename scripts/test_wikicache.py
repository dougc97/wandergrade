"""scripts/dev/wikicache.mjs serves Wikimedia's new URL form, and the old form on request.

    /usr/bin/python3 scripts/test_wikicache.py

Skips (exit 0) when node is not installed. Offline: a temporary cache holds
two of the live answers of 2026-11-30 (scripts/fixtures/wikimedia_api_2026-11-30)
and one image, and enableWikiCache is driven with fake CDP events.

Since September 2026 Wikimedia's APIs hand back every thumb on
thumb.wikimedia.org and a utm_* tail on every image URL; the cache holds only
that form. These checks hold:
  * by default (WC_FORM unset) an API answer is served as recorded: the new
    form, counted in stats.apiNew;
  * WC_FORM=old serves the same answer in the old form (upload.wikimedia.org,
    no query, the steps as they are), counted in stats.apiOld: Commons'
    thumbattribs srcset keeps its " 2x", the JSON still parses;
  * an image asked in the old form (or on the other host) is served from the
    cached new-form copy by its file path (stats.norm), with no live request
    (WC_OFFLINE=1: stats.offline stays 0); cacheKey(url) names that copy, for
    a harness that serves cached images by key;
  * a real miss under WC_OFFLINE=1 still answers 503.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WC = os.path.join(ROOT, "scripts", "dev", "wikicache.mjs")
LIVE = os.path.join(ROOT, "scripts", "fixtures", "wikimedia_api_2026-11-30")
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []

node = shutil.which("node")
if not node:
    print("SKIP: node not installed")
    sys.exit(0)

API = ("https://en.wikipedia.org/w/api.php?action=query&format=json&origin=*&prop=pageimages&piprop=thumbnail|original|name"
       "&pithumbsize=1600&redirects=1&titles=Giza%20pyramid%20complex")
CAPI = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&origin=*&prop=imageinfo&iiprop=url|size|extmetadata"
        "&iiurlwidth=1600&iiextmetadatafilter=Artist|LicenseShortName|LicenseUrl|License&titles=File%3ABaobabs%20on%20Kubu%20island%2C%20Botswana.jpg")
NEW_IMG = ("https://thumb.wikimedia.org/wikipedia/commons/thumb/9/96/Pyramids_of_the_Giza_Necropolis.jpg/960px-Pyramids_of_the_Giza_Necropolis.jpg"
           "?utm_source=en.wikipedia.org&utm_campaign=api&utm_content=thumbnail")
OLD_IMG = "https://upload.wikimedia.org/wikipedia/commons/thumb/9/96/Pyramids_of_the_Giza_Necropolis.jpg/960px-Pyramids_of_the_Giza_Necropolis.jpg"
MISS_IMG = "https://upload.wikimedia.org/wikipedia/commons/thumb/0/00/Nowhere.jpg/960px-Nowhere.jpg"

DRIVE = r"""
const [wc, urls] = [process.argv[1], JSON.parse(process.argv[2])];
const m = await import(wc);
const out = { form: m.FORM, got: {} };
let handler = null;
const on = (f) => { handler = f; };
const send = async (method, p) => { if (method === 'Fetch.fulfillRequest') out.got[p.requestId] = { code: p.responseCode, body: Buffer.from(p.body, 'base64').toString('utf8') }; };
await m.enableWikiCache(send, on);
for (const u of urls) await handler({ method: 'Fetch.requestPaused', params: { requestId: u, request: { url: u } } });
out.keys = Object.fromEntries(urls.map((u) => [u, m.cacheKey(u)]));
out.stats = m.stats;
console.log(JSON.stringify(out));
"""


def drive(d, form, offline=True):
    env = {k: v for k, v in os.environ.items() if k not in ("WC_FORM", "WC_OFFLINE", "WC_DIR")}
    env["WC_DIR"] = d
    if form:
        env["WC_FORM"] = form
    if offline:
        env["WC_OFFLINE"] = "1"
    p = subprocess.run([node, "--input-type=module", "-e", DRIVE, "file://" + WC, json.dumps([API, CAPI, OLD_IMG, NEW_IMG, MISS_IMG])],
                       capture_output=True, text=True, timeout=60, env=env)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (p.stderr or p.stdout)[-600:]}


def put(d, url, body, ctype):
    key = hashlib.sha1(url.encode()).hexdigest()
    with open(os.path.join(d, key + ".bin"), "wb") as f:
        f.write(body)
    with open(os.path.join(d, key + ".json"), "w") as f:
        json.dump({"url": url, "status": 200, "headers": [["content-type", ctype]]}, f)
    return key


with tempfile.TemporaryDirectory() as d:
    giza = open(os.path.join(LIVE, "pageimages_giza.json"), "rb").read()
    kubu = open(os.path.join(LIVE, "commons_pinned_jpeg_kubu.json"), "rb").read()
    put(d, API, giza, "application/json; charset=utf-8")
    put(d, CAPI, kubu, "application/json; charset=utf-8")
    img_key = put(d, NEW_IMG, b"JPEG-BYTES", "image/jpeg")
    new, old = drive(d, None), drive(d, "old")

results.append(ok("error" not in new and "error" not in old, "wikicache.mjs ran under node (%s)" % (new.get("error") or old.get("error") or "")))
ng, og = new.get("got", {}), old.get("got", {})
results.append(ok(new.get("form") == "new" and (ng.get(API) or {}).get("body") == giza.decode() and (ng.get(CAPI) or {}).get("body") == kubu.decode()
                  and (new.get("stats") or {}).get("apiNew") == 2 and (new.get("stats") or {}).get("apiOld") == 0,
                  "by default the API answers are served as recorded, the new form (2 new, 0 old: %s)" % new.get("stats")))
try:
    oj, ok_ = json.loads(og[API]["body"]), json.loads(og[CAPI]["body"])
    pg = list(oj["query"]["pages"].values())[0]
    ii = list(ok_["query"]["pages"].values())[0]["imageinfo"][0]
except Exception as e:
    oj = ok_ = pg = ii = None
    print("  (old form unreadable: %s)" % e)
results.append(ok(old.get("form") == "old" and pg is not None
                  and pg["thumbnail"]["source"] == OLD_IMG.replace("960px", "1920px")
                  and pg["original"]["source"] == "https://upload.wikimedia.org/wikipedia/commons/9/96/Pyramids_of_the_Giza_Necropolis.jpg"
                  and pg["thumbnail"]["width"] == 1600,
                  "WC_FORM=old: the pageimages answer in the old form (the 1920px thumb on upload.wikimedia.org, no query; "
                  "the original likewise) (%s)" % (pg and pg["thumbnail"]["source"])))
results.append(ok(ii is not None and "?utm_" not in og[CAPI]["body"] and "thumb.wikimedia.org" not in og[CAPI]["body"]
                  and ii["thumburl"].startswith("https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/")
                  and ii["thumbattribs"]["srcset"].endswith(".jpg 2x") and ii["descriptionurl"].startswith("https://commons.wikimedia.org/wiki/")
                  and (old.get("stats") or {}).get("apiOld") == 2 and (old.get("stats") or {}).get("apiNew") == 0,
                  "and Commons' imageinfo: no utm tail and no thumb host left, the srcset's \" 2x\" kept, the file page "
                  "untouched (2 old, 0 new: %s)" % old.get("stats")))
for name, r in (("default", new), ("old", old)):
    g = r.get("got", {})
    results.append(ok((g.get(OLD_IMG) or {}).get("body") == "JPEG-BYTES" and (g.get(NEW_IMG) or {}).get("body") == "JPEG-BYTES"
                      and (r.get("keys") or {}).get(OLD_IMG) == img_key and (r.get("keys") or {}).get(NEW_IMG) == img_key
                      and (r.get("stats") or {}).get("norm") == 1 and (r.get("stats") or {}).get("offline") == 1
                      and (g.get(MISS_IMG) or {}).get("code") == 503,
                      "%s: an image asked in the old form is served from the cached new-form copy by its file path "
                      "(cacheKey names it; no live request: offline 1, the real miss, which answers 503) (%s)"
                      % (name, r.get("stats"))))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
