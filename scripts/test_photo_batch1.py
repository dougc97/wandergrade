#!/usr/bin/env python3
"""Photo audit batch 1 (Doug's calls, 2026-11-30), without the network.

    /usr/bin/python3 scripts/test_photo_batch1.py

The November 2026 photo audit (docs/photo-audit-2026-11/batch1 in the
workspace) proposed 40 cards; Doug said "proceed with your recommendations":

  * APPLY (31): 20 "Top things to do" rows get "p": "File:<name>" (activitySubject
    returns it, actPhoto -> wikiIconic asks en.wikipedia's pageimages for the
    File: page, which answers with the file itself) and 11 hero galleries pin
    a Commons file {"file", "label"} in the old title's place (commonsPhoto,
    with the licence rule). Each file was checked through Commons imageinfo on
    2026-11-30: a licence PHOTO_LICENCE_OK passes, the original's long side at
    least 2400 px (Botswana's Kubu Island 2399, Doug's exception), not on
    public/photo-skip.json, not caught by PHOTO_BAD, and looked at;
  * SKIP (3) and NO CHANGE (6): those guides keep exactly what a012f9f showed
    (gallery, and each row's title, "p" and "sp"), Nigeria's opener still the
    title "Zuma Rock" (gallery_drops.py KEEP);
  * Colombia's opener keeps the label "Cocora Valley" at index 0
    (gallery_drops.py FIRST);
  * Cyprus' "Nightlife (Ayia Napa)" row asked for the same subject as the
    Beaches row ("Ayia Napa"), so the thumbnails' de-dupe (two rows, one
    picture: of the two identical lookups, the first to land shows it --
    Beaches in every headless run, Nightlife on its emoji) gave it no photo;
    it now names the Beaches row's new file, so, as on main, it doesn't fall
    back to the old 1022 px Ayia Napa beach;
  * Niger: the Aïr row's old subject "Aïr Mountains" leads with
    Timia_valley.JPG (800 px), which the hero left out while the row showed
    it; the row now shows a well in the Aïr, so the gallery title "Aïr
    Mountains" is gone too and the 800 px photo can't come back as a slide;
  * no "Where to stay" chip can move: every changed row gives
    gen_stay_spots.act_places the same places as before (a parenthetical,
    or the old place kept in "sp"), and every pinned slide's label is the
    place the slide showed (Cape Verde's reads "Fontainhas, Santo Antão",
    Vanuatu's drops "(Vanuatu)", the labels the sheet gave);
  * each new file is a keep in scripts/photo_verdicts.json.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import gallery_entry  # noqa: E402
import gen_stay_spots  # noqa: E402  (import-safe: it asks Wikipedia only from main())

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []

with open(os.path.join(ROOT, "public", "activities.json"), encoding="utf-8") as f:
    acts = json.load(f)
with open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8") as f:
    APP = f.read()
with open(os.path.join(ROOT, "public", "photo-skip.json"), encoding="utf-8") as f:
    SKIP = set(json.load(f)["files"])
with open(os.path.join(ROOT, "scripts", "photo_verdicts.json"), encoding="utf-8") as f:
    KEEP = set(json.load(f)["keep"])
PHOTO_BAD = re.compile(re.search(r"^const PHOTO_BAD = /(.*)/i;$", APP, re.M).group(1), re.I)

# card -> (iso, row index, the row's title, the file, its stay places at a012f9f)
ROWS = {
    1: ("AR", 2, "Wine country (Mendoza)", "Vineyard_in_Mendoza,_Argentina.jpg", ["Mendoza"]),
    2: ("KG", 2, "Alpine lake (Issyk-Kul)", "Issyk-Kul,_Kyrgyzstan_(42812885110).jpg", ["Issyk-Kul"]),
    3: ("SD", 0, "Pyramids (Meroë)", "Meroe_Pyramids_-_33110830438.jpg", ["Meroë"]),
    4: ("MG", 0, "Baobab avenue (Morondava)", "Avenue_of_Baobabs_(45333912101).jpg", ["Morondava"]),
    6: ("DJ", 1, "Whale sharks (Gulf of Tadjoura)",
        "Plage_de_l'île_Moucha_avec_des_groupes_d'oiseaux_marins_le_long_de_la_mer_émeraude,_Djibouti.jpg",
        ["Gulf of Tadjoura"]),
    7: ("KP", 1, "Mass Games (when held)", "Arirang_Mass_Games,_Pyongyang,_North_Korea.jpg", []),
    8: ("BZ", 0, "Reef & diving (Blue Hole)", "Belize_Blue_Hole_(TMP)_(16912331906).jpg", ["Blue Hole"]),
    9: ("EG", 1, "Nile cruises & temples (Luxor, Aswan)", "Aswan_Nile_R17.jpg", ["Luxor", "Aswan"]),
    10: ("MZ", 3, "Safari (Gorongosa)",
         "African_Elephant_-_Loxodonta_africana,_Gorongosa_National_Park,_Mozambique_(32440062318).jpg", ["Gorongosa"]),
    11: ("NI", 3, "Lake Nicaragua", "Concepción_volcano_-_Ometepe_island.jpg", ["Lake Nicaragua"]),
    12: ("MM", 2, "Pagodas (Yangon)", "2016_Rangun,_Pagoda_Sule_(01).jpg", ["Yangon"]),
    13: ("NE", 1, "Aïr Mountains & Ténéré", "Un_puit_pastorale_dans_les_massifs_de_l'Aïr_(cropped).jpg", ["Aïr Mountains"]),
    14: ("CR", 1, "Beaches & surf (Tamarindo)", "Tamarindo_beach-Guanacaste-Costa_Rica.jpg", ["Tamarindo"]),
    15: ("GL", 3, "Dog sledding", "Passionate_runners_(34697070156).jpg", ["Dog sledding"]),
    16: ("BA", 3, "Rafting (Tara)", "Tara_River_Rafting.JPG", ["Tara"]),
    17: ("CY", 0, "Beaches (Ayia Napa, Paphos)", "Nissi_beach_Agia_Napa_aerial_(41913870610).jpg", ["Ayia Napa", "Paphos"]),
    19: ("TZ", 2, "Beaches & diving (Zanzibar)", "Nungwi,_Zanzibar_(51553981452).jpg", ["Zanzibar"]),
    20: ("UY", 2, "Wine country (Carmelo)", "Puente_de_Carmelo.jpg", ["Carmelo"]),
    21: ("GT", 3, "Volcano hikes (Acatenango)", "Fuego_volcano_in_Guatemala.jpg", ["Acatenango"]),
    22: ("ML", 3, "Niger River life", "Pirogue_010.jpg", ["Niger River"]),
}
# card -> (iso, gallery index, the title it replaced, the file, its label)
SLIDES = {
    5: ("EC", 2, "Cotopaxi", "Cotopaxi_National_Park_Cotopaxi_seen_from_the_trail_around_Laguna_de_Limpiopungo_04.jpg", "Cotopaxi"),
    24: ("CL", 0, "Valparaíso", "On_the_Hill,_Valparaíso_(Valparaiso),_Chile_(3927311373).jpg", "Valparaíso"),
    26: ("BW", 0, "Kubu Island", "Baobabs_on_Kubu_island,_Botswana.jpg", "Kubu Island"),
    29: ("CV", 2, "Fontainhas", "Fontainhas,_Santo_Antao,_Cabo_Verde_2017-04_--2.jpg", "Fontainhas, Santo Antão"),
    30: ("CO", 0, "Cocora Valley", "Paisaje_Valle_del_Cocora.jpg", "Cocora Valley"),
    32: ("UG", 0, "Mountain gorilla", "Mountain_gorilla_(Gorilla_beringei_beringei)_eating.jpg", "Mountain gorilla"),
    35: ("VU", 1, "Champagne Beach (Vanuatu)", "Champagne_Beach_Espiritu_Santo_(28660966453).jpg", "Champagne Beach"),
    36: ("NE", 0, "Agadez Region", "Michael_martin_wüste_(49).jpg", "Agadez Region"),
    38: ("SL", 1, None, "A_Canoe_At_The_River_Number_2_-_Sierra_Leone.JPG", "River No. 2 Beach"),   # was a pin too
    39: ("PA", 0, "Panama City", "Panama_City_,_Panama.jpg", "Panama City"),
    40: ("TR", 0, "Hagia Sophia", "Hagia_Sophia_Mars_2013.jpg", "Hagia Sophia"),
}
# SKIP (18 NG, 34 LS, 37 EH) and NO CHANGE (23 AE, 25 TD, 27 LR, 28 PG, 31 HN, 33 GY): the galleries at a012f9f.
UNCHANGED = {
    "NG": ["Zuma Rock", "Aso Rock", "Lekki Conservation Centre", "Idanre", "Ile-Ife"],
    "LS": ["Maletsunyane Falls", "Sani Pass", "Katse Dam", "Drakensberg"],
    "EH": ["Es Semara Province", "El Marsa, Western Sahara", "St. Francis of Assisi Cathedral, Laayoune", "Laâyoune Province"],
    "AE": ["Sheikh Zayed Grand Mosque", "Dubai Marina", "Burj Al Arab", "Burj Khalifa"],
    "TD": ["Aloba Arch", "Toussidé", "Lakes of Ounianga", "Zakouma National Park", "Lake Yoa"],
    "LR": ["Lake Piso", "Monrovia", "Mount Nimba", "Bomi County"],
    "PG": ["Mount Hagen", "Tavurvur", "Rabaul", "Mount Wilhelm"],
    "HN": ["Pico Bonito", "Gracias", "Santa Rosa de Copán", "Tela", "Celaque National Park"],
    "GY": ["Shell Beach, Guyana", "Mount Roraima", "Kaieteur Falls", "Orinduik Falls"],
}
# ... and their rows' photo and stay inputs at a012f9f: [title, "p", "sp"] (not the
# wording "d", which a later text round may change without touching a photo).
UNCHANGED_ROWS = {
    "NG": [["Afrobeats & art (Lagos)", None, None], ["Sacred grove (Osun-Osogbo)", None, None],
           ["Carnival (Calabar)", None, None], ["Rock & capital (Abuja, Zuma Rock)", None, None]],
    "LS": [["Pony trekking", None, None], ["Sani Pass & highest pub", None, None],
           ["Waterfall (Maletsunyane)", "Maletsunyane Falls", None], ["Skiing (Afriski)", None, None]],
    "EH": [["Kitesurfing lagoon (Dakhla)", None, None], ["Desert-coast drives", None, None],
           ["Dune landscapes", None, None], ["Ocean fishing", None, None]],
    "AE": [["Skyline & luxury (Dubai)", None, None], ["Desert safari", "File:A car on Dubai Dune bashing.jpg", "Desert safari"],
           ["Beaches & malls (Dubai)", None, None], ["Nightlife (Dubai)", None, None]],
    "TD": [["Elephants (Zakouma)", None, None], ["Arches & oasis (Ennedi)", None, None],
           ["Desert lakes (Ounianga)", "Lakes of Ounianga", None], ["Volcanoes (Tibesti)", None, None]],
    "LR": [["Surfing (Robertsport)", None, None], ["History (Monrovia)", None, None],
           ["Ecolodge & sanctuaries (Libassa)", None, None], ["Rainforest (Sapo)", None, None]],
    "PG": [["Sing-sing festivals (Highlands)", "New Guinea Highlands", None],
           ["Kokoda Track", "File:Kokoda track Papua New Guinea.JPG", "Kokoda Track"],
           ["Diving (Kimbe Bay, wrecks)", None, None], ["River villages (Sepik)", None, None]],
    "HN": [["Diving (Roatán, Utila)", None, None], ["Maya ruins (Copán)", "File:CPN GREAT PLAZA 03.jpg", None],
           ["Rainforest (Pico Bonito)", None, None], ["Birding (Lake Yojoa)", None, None]],
    "GY": [["Waterfall (Kaieteur)", None, None], ["Canopy walkway (Iwokrama)", "Iwokrama Forest", None],
           ["Savannah lodges (Rupununi)", "Rupununi savannah", None],
           ["Wooden cathedral (Georgetown)", "File:St George's Anglican Cathedral (13624918594).jpg", None]],
}
assert len(ROWS) + len(SLIDES) == 31 and set(UNCHANGED_ROWS) == set(UNCHANGED)


def subject(x):
    """app.js activitySubject for a row with a "p" (scripts/test_activity_subjects.py
    holds the full mirror equal to app.js under jsc)."""
    return x.get("p") or ""


def pinned(name):
    return "File:" + name.replace("_", " ")


print("1. the 20 rows show their new files")
bad = []
for card, (iso, i, title, name, places) in sorted(ROWS.items()):
    x = (acts.get(iso, {}).get("activities") or [None] * 9)[i] or {}
    if x.get("t") != title or subject(x) != pinned(name):
        bad.append((card, iso, i, x.get("t"), x.get("p")))
results.append(ok(not bad, "each row's \"p\" is its File: pin, on the row it was approved for (%s)" % (bad[:2] or "20 rows")))
moved = [(card, iso, gen_stay_spots.act_places(acts[iso]["activities"][i]))
         for card, (iso, i, title, name, places) in sorted(ROWS.items())
         if gen_stay_spots.act_places(acts[iso]["activities"][i]) != places]
results.append(ok(not moved, "and gives gen_stay_spots the same stay places as at a012f9f, so no chip moves (%s)" % moved[:2]))
sp = {iso: acts[iso]["activities"][i].get("sp") for iso, i in (("NE", 1), ("NI", 3), ("GL", 3))}
results.append(ok(sp == {"NE": "Aïr Mountains", "NI": "Lake Nicaragua", "GL": "Dog sledding"},
                  "the three rows without a parenthetical keep their old place in \"sp\" (%s)" % sp))

print("2. the 11 slides pin their new files")
bad = []
for card, (iso, i, old, name, label) in sorted(SLIDES.items()):
    g = acts.get(iso, {}).get("gallery") or []
    want = {"file": name.replace("_", " "), "label": label}
    if i >= len(g) or g[i] != want:
        bad.append((card, iso, i, g[i] if i < len(g) else None))
results.append(ok(not bad, "each gallery entry is {file, label} at the old title's place (%s)" % (bad[:2] or "11 slides")))
co, ng = acts["CO"]["gallery"][0], acts["NG"]["gallery"][0]
results.append(ok(gallery_entry.label(co) == "Cocora Valley" and ng == "Zuma Rock",
                  "Colombia still opens on the label 'Cocora Valley', Nigeria on the title 'Zuma Rock' (%r, %r)" % (co, ng)))

print("3. SKIP and NO CHANGE keep what a012f9f showed")
diff = {iso: acts[iso].get("gallery") for iso, g in UNCHANGED.items() if acts[iso].get("gallery") != g}
results.append(ok(not diff, "NG LS EH (skipped) and AE TD LR PG HN GY (no good candidate): galleries as they were (%s)" % diff))
diff = {iso: [[x.get("t"), x.get("p"), x.get("sp")] for x in acts[iso].get("activities") or []]
        for iso, rows in UNCHANGED_ROWS.items()}
diff = {iso: r for iso, r in diff.items() if r != UNCHANGED_ROWS[iso]}
results.append(ok(not diff, "and their rows' titles, \"p\" and \"sp\" in activities.json are as they were (%s)"
                  % json.dumps(diff, ensure_ascii=False)[:300]))

print("4. Cyprus' nightlife row and Niger's gallery")
cy = acts["CY"]["activities"]
results.append(ok(cy[2]["t"] == "Nightlife (Ayia Napa)" and subject(cy[2]) == subject(cy[0]) == pinned(ROWS[17][3])
                  and gen_stay_spots.act_places(cy[2]) == ["Ayia Napa"],
                  "'Nightlife (Ayia Napa)' names the Beaches row's file: as on main (where both rows asked for 'Ayia Napa'), "
                  "of the two identical lookups the first to land shows the photo (Beaches in every headless run); "
                  "its stay place is unchanged"))
lt = re.search(r"^function loadActivityThumbs\(.*?^\}", APP, re.M | re.S)
results.append(ok(bool(lt) and "if (used.has(k)) { none(slot); return; }" in lt.group(0),
                  "app.js loadActivityThumbs still shows one picture once (a second row with it gets its emoji)"))
ne = acts["NE"]["gallery"]
results.append(ok(ne == [{"file": "Michael martin wüste (49).jpg", "label": "Agadez Region"}, "Djado Plateau", "Agadez Mosque",
                         "Musée national Boubou-Hama"],
                  "Niger's gallery: the dune photo leads, the title 'Aïr Mountains' (lead image Timia_valley.JPG, "
                  "800 px) is gone, nothing else moved (%s)" % json.dumps(ne, ensure_ascii=False)))
subs = [subject(x) or x.get("t") for x in acts["NE"]["activities"]]
results.append(ok("Aïr Mountains" not in subs and not any("Timia" in json.dumps(e) for e in ne),
                  "no Niger row or slide asks for 'Aïr Mountains' or pins Timia_valley.JPG"))

print("5. the files themselves")
names = [v[3] for v in ROWS.values()] + [v[3] for v in SLIDES.values()]
keys = [gallery_entry.file_key(n) for n in names]
results.append(ok(len(set(keys)) == 31, "31 different files"))
results.append(ok(not [k for k in keys if k in SKIP or PHOTO_BAD.search(k)],
                  "none is on public/photo-skip.json or caught by app.js PHOTO_BAD"))
results.append(ok(not [k for k in keys if k not in KEEP], "each is a keep in scripts/photo_verdicts.json"))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
