#!/usr/bin/env python3
"""Daily grocery prices from Shwapno + Meena Bazar + Agora + Prince Bazar -> prices.json.
Stdlib only. Partial results are fine: missing items keep previous values.
Prices written are BDT per app unit (kg / litre / piece / 100g for spices)."""
import base64, http.client, json, re, statistics, sys, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "prices.json"
UA = {"User-Agent": "DailyMeal price updater (github.com/dailymealbd/daily-meal)"}

# id: (search term, unit, include words, exclude words)
ITEMS = {
 "rice": ("miniket rice", "kg", ["rice"], ["chinigura","brown","black","flour","roti","paper"]),
 "rice-miniket": ("miniket rice", "kg", ["miniket","minicate"], ["chinigura","brown","black","flour"]),
 "rice-nazirshail": ("nazirshail rice", "kg", ["nazir","najir"], ["chinigura","brown","black","flour","katari"]),
 "rice-28": ("28 rice", "kg", ["28","paijam"], ["chinigura","brown","black","flour"]),
 "rice-katari": ("katari rice", "kg", ["katari"], ["chinigura","brown","black","flour"]),
 "rice-lal": ("lal chal", "kg", ["lal","red rice","brown rice"], ["flour"]),
 "rice-chinigura": ("chinigura rice", "kg", ["chinigura","chini gura"], ["flour"]),
 "atta": ("atta", "kg", ["atta"], ["maida"]),
 "masoor": ("moshur dal", "kg", ["moshur","masoor"], []),
 "mug": ("moog dal", "kg", ["moog","mug"], ["vaza","papar"]),
 "chola": ("chola", "kg", ["chola"], ["vaza"]),
 "oil": ("soyabean oil", "litre", ["soyabean","soybean"], ["mustard","olive","sunflower","rice bran"]),
 "mustard-oil": ("mustard oil", "litre", ["mustard"], []),
 "egg": ("egg", "piece", ["egg"], ["noodle","cake","powder","brown","grade","tray","shampoo"]),
 "milk": ("milk", "litre", ["milk"], ["powder","condensed","chocolate","flavored","flavoured","drink"]),
 "potato": ("potato", "kg", ["potato","alu"], ["chips","powder"]),
 "onion": ("onion", "kg", ["onion","piyaj"], ["powder","paste","fried"]),
 "tomato": ("tomato", "kg", ["tomato"], ["sauce","ketchup","paste"]),
 "carrot": ("carrot", "kg", ["carrot","gajor"], []),
 "pumpkin": ("pumpkin", "kg", ["pumpkin","misti kumra"], []),
 "banana": ("banana", "piece", ["banana","kola"], ["chips"]),
 "sugar": ("sugar", "kg", ["sugar","chini"], ["free","substitute"]),
 "salt": ("salt", "kg", ["salt","lobon"], []),
 "chicken": ("chicken", "kg", ["chicken"], ["sausage","nugget","powder","masala","soup","live"]),
 "beef": ("beef", "kg", ["beef"], ["keema","sausage","powder","masala"]),
 "tilapia": ("telapiya", "kg", ["telapiya","tilapia"], []),
 "rui": ("rui fish", "kg", ["rui"], []),
 "pangas": ("pangas", "kg", ["pangas"], []),
 "ilish": ("hilsha", "kg", ["hilsha","ilish","hilsa"], []),
 "shrimp": ("chingri", "kg", ["chingri","shrimp","prawn"], []),
 "ada": ("ginger", "kg", ["ginger","ada"], ["paste","powder","tea"]),
 "rosun": ("garlic", "kg", ["garlic","rosun"], ["paste","powder"]),
 "kachamorich": ("green chilli", "kg", ["chilli","morich"], ["powder","sauce","pickle"]),
 "lebu": ("lemon", "piece", ["lemon","lebu"], ["juice","drink"]),
 "shosha": ("cucumber", "kg", ["cucumber","shosha"], []),
 "begun": ("brinjal", "kg", ["brinjal","begun","eggplant"], []),
 "fulkopi": ("cauliflower", "kg", ["cauliflower","fulkopi"], []),
 "badhakopi": ("cabbage", "kg", ["cabbage","badhakopi"], []),
 "muri": ("puffed rice", "kg", ["puffed rice","muri"], []),
 "suji": ("suji", "kg", ["suji","semolina"], []),
 "maida": ("maida", "kg", ["maida"], []),
 "ghee": ("ghee", "kg", ["ghee"], []),
 "doi": ("sour curd", "kg", ["curd","doi","yogurt","yoghurt"], ["drink"]),
 "spice:holud": ("turmeric powder", "100g", ["turmeric","holud"], []),
 "spice:morich": ("chilli powder", "100g", ["chilli powder","morich"], ["green"]),
 "spice:dhonia": ("coriander powder", "100g", ["coriander powder","dhonia"], ["leaf"]),
 "spice:jira": ("cumin powder", "100g", ["cumin","jira","jeera"], ["black","shahi","bhaja"]),
}

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")

def qty_in_unit(name, unit):
    """Pack quantity expressed in the app unit, from a product name."""
    n = name.lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(kg|gm|g|ml|ltr|litre|liter|l)\b", n)
    if m:
        v, u = float(m.group(1)), m.group(2)
        grams = v * 1000 if u == "kg" else v if u in ("gm", "g") else None
        ml = v * 1000 if u in ("ltr", "litre", "liter", "l") else v if u == "ml" else None
        if unit == "kg" and grams: return grams / 1000
        if unit == "100g" and grams: return grams / 100
        if unit == "litre" and ml: return ml / 1000
        if unit == "kg" and ml: return ml / 1000  # oils/ghee ~1kg per litre
        return None
    if unit == "piece":
        m = re.search(r"(\d+)\s*(pcs|pc|piece|pieces)\b", n)
        return float(m.group(1)) if m else 1.0
    if unit == "kg" and re.search(r"\b(loose|kg)\b", n):
        return 1.0
    return None

GLOBAL_EXCLUDE = ["shampoo","soap","gel","cream","lotion","chips","biscuit","cake",
 "noodle","sauce","ketchup","hair","face","skin","wash","cleanser","scrub","mask",
 "serum","moistur","vitamin","supplement","candy","chocolate","juice","pickle",
 "jam","jelly","nugget","sausage","frozen","ready mix","khichuri","pilau","biryani",
 "paratha","puri","singara","samosa","roll","burger","pizza","sandwich","cookie",
 "cracker","popcorn","cereal","oats","coffee","condensed","flavored","flavoured",
 "omega","organic","duck","quail","cubes","icing","substitute","pellet","tablet",
 "capsule","syrup","toothpaste","detergent","cleaner","tissue","diaper","sanitary",
 "perfume","deodorant","body spray","lip","nail","makeup","foundation","powder puff"]

# Plausible BDT-per-unit bounds. Anything outside is a different product
# (cosmetics, snacks, small-pack extrapolation) and must never enter the app.
BOUNDS = {
 "rice":(45,140),"rice-miniket":(50,130),"rice-nazirshail":(55,150),"rice-28":(40,110),"rice-katari":(70,220),"rice-lal":(60,220),"rice-chinigura":(120,320),"atta":(35,90),"masoor":(90,220),"mug":(90,260),"chola":(70,220),
 "oil":(140,280),"mustard-oil":(220,550),"egg":(8,20),"milk":(70,180),
 "potato":(20,110),"onion":(35,180),"tomato":(30,220),"carrot":(35,200),
 "pumpkin":(25,140),"banana":(5,30),"sugar":(85,170),"salt":(25,80),
 "chicken":(140,380),"beef":(550,1150),"tilapia":(150,420),"rui":(250,700),
 "pangas":(140,420),"ilish":(900,3200),"shrimp":(350,1600),"ada":(90,350),
 "rosun":(90,420),"kachamorich":(40,320),"lebu":(4,35),"shosha":(30,180),
 "begun":(30,180),"fulkopi":(25,160),"badhakopi":(25,140),"muri":(60,260),
 "suji":(55,180),"maida":(45,130),"ghee":(700,2600),"doi":(120,420),
 "spice:holud":(35,160),"spice:morich":(40,220),"spice:dhonia":(30,160),
 "spice:jira":(80,380),
}

def clean(cands, include, exclude, unit, fid=None):
    lo, hi = BOUNDS.get(fid, (0, float("inf")))
    vals = []
    for name, price in cands:
        low = name.lower()
        if not any(w in low for w in include): continue
        if any(w in low for w in exclude): continue
        if any(w in low for w in GLOBAL_EXCLUDE): continue
        # oils only for the two oil items; elsewhere "oil" means cosmetics/fried
        if fid not in ("oil", "mustard-oil") and " oil" in low: continue
        q = qty_in_unit(name, unit)
        # Most households buy loose rice, not packets: for rice varieties
        # only loose/bulk/per-kg listings count, priced per kg.
        if fid and fid.startswith("rice-"):
            if ("pack" in low or "pkt" in low) and "loose" not in low: continue
            # explicit pack weight (5kg/10kg) = packet rice, skip; loose
            # listings carry no weight or say loose/bulk/per kg
            if q and not any(w in low for w in ("loose","bulk","per kg","/kg")): continue
            if not q and lo <= price <= hi: q = 1.0
        if not q or not price or price <= 0: continue
        # kg/litre staples: ignore tiny packs whose per-kg extrapolation explodes
        if unit in ("kg", "litre") and q < 0.2: continue
        v = price / q
        if not (lo <= v <= hi): continue
        vals.append(v)
    if not vals: return None
    med = statistics.median(vals)
    vals = [v for v in vals if med / 1.8 <= v <= med * 1.8] or vals
    return round(statistics.median(vals), 2)

def prince(term):
    # Prince Bazar BD shop API (princebazarbd.com front end calls this).
    url = "https://ba.princebazarbd.com/api/global-search/" + urllib.parse.quote(term)
    data = json.loads(fetch(url))
    products = ((data.get("data") or {}).get("products") or []) if isinstance(data, dict) else []
    out, seen = [], set()
    for p in products:
        name = (p.get("ItemName") or "").strip()
        if not name or name.lower() in seen: continue
        seen.add(name.lower())
        try:
            price = float(p.get("CurrentSellingPrice") or 0)
        except Exception:
            continue
        if price > 0:
            out.append((name, price))
    return out

def shwapno(term):
    html = fetch("https://www.shwapno.com/search?q=" + urllib.parse.quote(term))
    out = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try: data = json.loads(block)
        except Exception: continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, dict):
                if d.get("@type") == "Product":
                    offers = d.get("offers") or {}
                    if isinstance(offers, list): offers = offers[0] if offers else {}
                    try: out.append((d.get("name", ""), float(offers.get("price"))))
                    except Exception: pass
                stack.extend(d.values())
            elif isinstance(d, list):
                stack.extend(d)
    if not out:  # fallback: name ... ৳price Per 1kg/piece patterns
        text = re.sub(r"<[^>]+>", " ", html)
        for name, price in re.findall(r"([A-Za-z][A-Za-z0-9 ()\-]{3,60}?)\s*৳\s*([\d,]+(?:\.\d+)?)\s*Per", text):
            out.append((name.strip(), float(price.replace(",", ""))))
    return out

def agora(term):
    # Agora Superstores search API (agorasuperstores.com front end; q is base64).
    q = urllib.parse.quote(base64.b64encode(term.encode()).decode())
    data = json.loads(fetch("https://agorasuperstores.com/products/search?q=" + q + "&location=Dhaka"))
    out = []
    for p in data.get("payload") or []:
        if p.get("is_out_of_stock"): continue
        name = (p.get("detail") or p.get("name") or "").strip()
        try: price = float(p.get("offerPrice") or p.get("locationPrice") or 0)
        except Exception: continue
        if name and price > 0:
            # Agora loose staples are priced per kg with no weight in the name.
            if not re.search(r"\d\s*(kg|gm|g|ml|ltr|litre|liter|l|pcs|pc)\b", name.lower()):
                name += " loose 1kg"
            out.append((name, price))
    return out

def meena(term):
    # Meena Bazar Online search API (meenabazaronline.com front end).
    payload = json.dumps({"StartSl":1,"NoOfItem":15,"TagName":term,"ThumbSize":"lg",
                          "SubUnitId":2,"AreaId":1}).encode()
    req = urllib.request.Request("https://mbonlineapi.com/api/front/search/product",
        data=payload, headers={**UA, "Content-Type":"application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
        except http.client.IncompleteRead as e:
            raw = e.partial  # Meena API closes early; partial may be whole JSON
        try:
            data = json.loads(raw.decode("utf-8","ignore")); break
        except Exception:
            if attempt == 5: raise
    out = []
    for p in ((data.get("data") or {}).get("product") or []):
        name = (p.get("ItemDisplayName") or "").strip()
        try: price = float(p.get("DiscountSalesPrice") or p.get("UnitSalesPrice") or 0)
        except Exception: continue
        if name and price > 0:
            out.append((name, price))
    return out


def main():
    prev = {}
    if OUT.exists():
        try: prev = json.loads(OUT.read_text()).get("prices", {})
        except Exception: prev = {}
    prices, fresh = dict(prev), 0
    for fid, (term, unit, inc, exc) in ITEMS.items():
        vals = []
        for src in (shwapno, meena, agora, prince):
            try:
                v = clean(src(term), inc, exc, unit, fid)
                if v: vals.append(v)
            except Exception as e:
                print(fid, src.__name__, "failed:", e, file=sys.stderr)
        if vals:
            prices[fid] = round(statistics.median(vals), 2)
            fresh += 1
            print(fid, vals, "->", prices[fid])
    if fresh < 5:
        print("Too few fresh prices (%d); keeping previous prices.json" % fresh)
        return 0
    OUT.write_text(json.dumps({
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "Shwapno + Meena Bazar + Agora + Prince Bazar median",
        "prices": prices,
    }, ensure_ascii=False, indent=1) + "\n")
    print("Wrote", OUT, "fresh items:", fresh)
    return 0

if __name__ == "__main__":
    sys.exit(main())
