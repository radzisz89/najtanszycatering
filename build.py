#!/usr/bin/env python3
"""Generator statycznej strony najtanszycatering.pl.

Użycie: python3 build.py  ->  wynik w ./dist
Dane cenowe: ./data/caterings.json (tylko zweryfikowane liczby ze źródłem).
"""
import json, html, os, shutil, statistics
from pathlib import Path

ROOT = Path(__file__).parent
SRC, DIST = ROOT / "src", Path(os.environ.get("DIST_DIR", ROOT / "docs"))
DATA = Path(os.environ.get("CATERINGS_JSON", ROOT / "data" / "caterings.json"))

# ---------------------------------------------------------------- konfiguracja
SITE = "https://najtanszycatering.pl"
SITE_NAME = "najtanszycatering.pl"
UPDATED_ISO = "2026-12-08"
UPDATED_TXT = "8 grudnia 2026"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PUB = CONFIG["publisher"]
EXCLUDED = set(CONFIG.get("excluded_brands", []))
GSC_TOKEN = CONFIG.get("gsc_verification")
OVERRIDE = set(CONFIG.get("price_verified_override", []))
PROMO_EXCLUDED = set(CONFIG.get("promo_excluded", []))
HIDE_PROMOS = bool(CONFIG.get("hide_promos", False))

esc = html.escape


def zl(v):
    return f"{v:,.2f}".replace(",", " ").replace(".", ",") + " zł"


def zl_short(v):
    return f"{v:,.2f}".replace(",", " ").replace(".", ",")


# ---------------------------------------------------------------- dane
def num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace("zł", "").replace(",", ".").strip())
    except ValueError:
        return None


def load_rows():
    if not DATA.exists():
        return []
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    rows = []
    for r in raw:
        if r.get("brand") in EXCLUDED:
            continue
        price = num(r.get("price_2000_standard"))
        if r.get("needs_manual_check") and r.get("brand") not in OVERRIDE:
            price = None
        kcal = num(r.get("kcal_basis")) or 2000.0
        fee = num(r.get("delivery_fee_per_day"))
        total = round(price + (fee or 0), 2) if price else None
        mc = r.get("menu_choice")
        mc_price = num(r.get("menu_choice_price_2000"))
        if isinstance(mc, dict):
            mc_price = mc_price or num(mc.get("price_2000") or mc.get("price"))
            mc = mc.get("available")
        rows.append({
            "brand": r.get("brand"),
            "url": r.get("official_url"),
            "src": r.get("pricing_url") or r.get("official_url"),
            "diet": r.get("price_2000_diet_name"),
            "base": price,
            "fee": fee,
            "price": total,
            "kcal": kcal,
            "per1000": round(total / kcal * 1000, 2) if total else None,
            "menu": mc,
            "menu_price": mc_price,
            "weekend": r.get("weekend_delivery"),
            "coverage": r.get("delivery_coverage"),
            "diets": r.get("diet_types"),
            "promo": None if (HIDE_PROMOS or r.get("brand") in PROMO_EXCLUDED) else r.get("official_promo"),
            "notes": r.get("notes"),
            "accessed": r.get("accessed") or UPDATED_ISO,
        })
    return rows


ROWS = load_rows()
PRICED = sorted([r for r in ROWS if r["price"]], key=lambda r: r["price"])
BY1000 = sorted([r for r in ROWS if r["per1000"]], key=lambda r: r["per1000"])


def yesno(v):
    if v is True:
        return '<span class="yes">tak</span>'
    if v is False:
        return '<span class="no">nie</span>'
    return '<span class="no">brak danych</span>'


def diets_txt(d):
    if not d:
        return "brak danych"
    if isinstance(d, list):
        return esc(", ".join(map(str, d[:6])))
    return esc(str(d))


def brand_cell(r):
    link = f'<a href="{esc(r["url"])}" rel="nofollow noopener">{esc(r["brand"])}</a>' if r["url"] else esc(r["brand"])
    diet = f'<br><span class="src">{esc(r["diet"])}</span>' if r.get("diet") else ""
    return f'{link}{diet}<br><span class="src">źródło: <a href="{esc(r["src"])}" rel="nofollow noopener">cennik</a>, {esc(r["accessed"])}</span>'


def fee_txt(r):
    if r["fee"] is None:
        return '<span class="no">brak informacji</span>'
    return "w cenie" if r["fee"] == 0 else "+" + zl(r["fee"])


def price_table(rows, mode="price", caption=None):
    if not rows:
        return ('<p class="empty">Ceny są właśnie weryfikowane w oficjalnych cennikach. Publikujemy wyłącznie '
                'liczby, które da się sprawdzić u źródła — tabela pojawi się tu po weryfikacji.</p>')
    cap = caption or (f"Ceny katalogowe za 1 dzień przy 2000 kcal, z dostawą, bez kodów rabatowych. Stan na {UPDATED_TXT}. "
                      "Gwiazdka (*) oznacza, że marka nie podaje na stronie kosztu dostawy, więc liczymy samą cenę diety.")
    first = ("Za 1000 kcal", "per1000") if mode == "per1000" else ("Razem za dzień", "price")
    out = [f'<div class="table-wrap"><table><caption>{esc(cap)}</caption><thead><tr>'
           f'<th scope="col">#</th><th scope="col">Catering</th><th scope="col">{first[0]}</th>'
           '<th scope="col">Cena diety</th><th scope="col">Dostawa</th>'
           f'<th scope="col">{"Razem za dzień" if mode == "per1000" else "Za 1000 kcal"}</th>'
           '<th scope="col">Wybór menu</th><th scope="col">Weekendy</th></tr></thead><tbody>']
    for i, r in enumerate(rows, 1):
        a = r[first[1]]
        b = r["price"] if mode == "per1000" else r["per1000"]
        out.append(
            f'<tr class="{"first" if i == 1 else ""}"><td class="pos">{i}</td><td class="who">{brand_cell(r)}</td>'
            f'<td class="price num" data-label="{first[0]}">{(zl(a) + ("*" if r["fee"] is None else "")) if a else "—"}</td>'
            f'<td class="num" data-label="Cena diety">{zl(r["base"]) if r["base"] else "—"}</td>'
            f'<td class="num" data-label="Dostawa">{fee_txt(r)}</td>'
            f'<td class="num" data-label="{"Razem za dzień" if mode == "per1000" else "Za 1000 kcal"}">{(zl(b) + ("*" if r["fee"] is None else "")) if b else "—"}</td>'
            f'<td data-label="Wybór menu">{yesno(r["menu"])}</td><td data-label="Weekendy">{yesno(r["weekend"])}</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def feature_table(rows):
    if not rows:
        return price_table([])
    out = ['<div class="table-wrap"><table><caption>Cechy oferty według informacji z oficjalnych stron marek. '
           f'Stan na {esc(UPDATED_TXT)}.</caption><thead><tr><th scope="col">Catering</th><th scope="col">Wybór menu</th>'
           '<th scope="col">Weekendy</th><th scope="col">Zasięg dostaw</th><th scope="col">Rodzaje diet</th></tr></thead><tbody>']
    for r in sorted(rows, key=lambda r: r["brand"].lower()):
        out.append(f'<tr><td class="who">{brand_cell(r)}</td><td data-label="Wybór menu">{yesno(r["menu"])}</td><td data-label="Weekendy">{yesno(r["weekend"])}</td>'
                   f'<td data-label="Zasięg dostaw">{esc(str(r["coverage"])) if r["coverage"] else "brak danych"}</td><td data-label="Rodzaje diet">{diets_txt(r["diets"])}</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def tags(rows, n=3):
    if not rows:
        return ('<div class="tags"><div class="tag"><span class="price">2000<span>kcal</span></span>'
                '<span class="who">Jedna kaloryczność dla wszystkich</span>'
                '<span class="what">żeby ceny dało się uczciwie porównać</span></div></div>')
    items = "".join(
        f'<a class="tag" href="#ceny"><span class="price num">{zl_short(r["price"])}<span>zł</span></span>'
        f'<span class="who">{esc(r["brand"])}</span><span class="what">{"za dzień z dostawą" if r["fee"] is not None else "za dzień, bez kosztu dostawy*"}, {int(r["kcal"])} kcal</span></a>'
        for r in rows[:n])
    return f'<div class="tags">{items}</div><p class="tags-note">Najniższe ceny katalogowe za dzień z dostawą, bez kodów. Stan na {UPDATED_TXT}.{" * Marka nie podaje na stronie kosztu dostawy, więc pokazujemy samą cenę diety." if any(r["fee"] is None for r in rows[:n]) else ""}</p>'


def stats():
    p = [r["price"] for r in PRICED if r["kcal"] == 2000]
    if len(p) < 2:
        return None
    return {"min": min(p), "max": max(p), "med": statistics.median(p), "n": len(p)}


# ---------------------------------------------------------------- szablon
NAV = [
    ("/", "Ceny"),
    ("/najtansza-dieta-pudelkowa/", "Najtańsza dieta"),
    ("/ranking-cateringow-dietetycznych/", "Ranking"),
    ("/dieta-pudelkowa-z-wyborem-menu/", "Z wyborem menu"),
    ("/ile-kosztuje-catering-dietetyczny/", "Ile to kosztuje"),
    ("/kody-rabatowe/", "Kody rabatowe"),
    ("/metodologia/", "Metodologia"),
]

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3 9.5 9.5 3H27a2 2 0 0 1 2 2v22a2 2 0 0 1-2 2H9.5L3 22.5z" '
        'fill="#FFE04A" stroke="#183A2E" stroke-width="2" stroke-linejoin="round"/><circle cx="9" cy="16" r="2.2" '
        'fill="#F8FAF6" stroke="#183A2E" stroke-width="1.6"/></svg>')


def publisher_lines():
    lines = [f'<p>Wydawca: {esc(PUB.get("full_name") or PUB["name"])}</p>']
    if PUB.get("nip"):
        lines.append(f'<p>NIP: {esc(PUB["nip"])}</p>')
    if PUB.get("address"):
        lines.append(f'<p>{esc(PUB["address"])}</p>')
    if PUB.get("email"):
        lines.append(f'<p><a href="mailto:{esc(PUB["email"])}">{esc(PUB["email"])}</a></p>')
    return "".join(lines)


def layout(path, title, desc, body, schema=(), crumbs=None, robots="index,follow"):
    url = SITE + path
    nav = "".join(f'<li><a href="{h}"{" aria-current=page" if h == path else ""}>{t}</a></li>' for h, t in NAV)
    crumb_html = ""
    if crumbs:
        parts = ['<a href="/">Strona główna</a>'] + [esc(c) for c in crumbs]
        crumb_html = f'<p class="crumbs">{" / ".join(parts)}</p>'
    gsc = f'<meta name="google-site-verification" content="{esc(GSC_TOKEN)}">' if GSC_TOKEN else ""
    ld = "".join(f'<script type="application/ld+json">{json.dumps(s, ensure_ascii=False)}</script>' for s in schema)
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:locale" content="pl_PL">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta name="theme-color" content="#183A2E">
{gsc}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/assets/fonts/bricolage-grotesque-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/style.css">
{ld}
</head>
<body>
<a class="skip" href="#tresc">Przejdź do treści</a>
<header class="site-head"><div class="head-in">
<a class="brand" href="/">{LOGO}<span>najtanszycatering<small>.pl</small></span></a>
<nav aria-label="Główna nawigacja"><ul>{nav}</ul></nav>
</div></header>
<main id="tresc">
{crumb_html}
{body}
</main>
<footer class="site-foot"><div class="foot-in">
<div><p><strong>najtanszycatering.pl</strong></p><p>Porównanie cen cateringów dietetycznych na podstawie oficjalnych cenników. Miejsca w zestawieniach nie są sprzedawane.</p></div>
<div><p><a href="/metodologia/">Metodologia</a></p><p><a href="/o-nas/">O nas i kontakt</a></p><p><a href="/polityka-prywatnosci/">Polityka prywatności</a></p></div>
<div>{publisher_lines()}<p>Aktualizacja danych: {UPDATED_TXT}</p></div>
</div></footer>
</body>
</html>
"""


def faq_html(faq):
    return "<h2>Najczęstsze pytania</h2>" + "".join(
        f"<details><summary>{esc(q)}</summary><p>{a}</p></details>" for q, a in faq)


def faq_schema(faq):
    import re
    strip = lambda s: re.sub("<[^>]+>", "", s)
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in faq]}


def crumbs_schema(path, name):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Strona główna", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": SITE + path}]}


def webpage_schema(path, title, desc):
    return {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
            "url": SITE + path, "inLanguage": "pl-PL", "dateModified": UPDATED_ISO,
            "publisher": {"@type": "Organization", "name": PUB.get("full_name") or PUB["name"], "url": SITE + "/"}}


def itemlist_schema(rows, name):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name,
            "itemListElement": [{"@type": "ListItem", "position": i, "name": r["brand"]}
                                for i, r in enumerate(rows, 1)]}


GUIDES = [
    ("/najtansza-dieta-pudelkowa/", "Najtańsza dieta pudełkowa", "ranking po cenie za 1000 kcal"),
    ("/ranking-cateringow-dietetycznych/", "Ranking cateringów dietetycznych 2026", "kolejność według ceny za dzień"),
    ("/najlepszy-catering-dietetyczny/", "Najlepszy catering dietetyczny", "jak wybrać ofertę dla siebie"),
    ("/dieta-pudelkowa-z-wyborem-menu/", "Dieta pudełkowa z wyborem menu", "kto ją ma i ile kosztuje"),
    ("/ile-kosztuje-catering-dietetyczny/", "Ile kosztuje catering dietetyczny", "dzień, 20 dni, miesiąc"),
    ("/kody-rabatowe/", "Kody rabatowe na catering", "tylko z oficjalnych źródeł"),
]


def guides_block(skip=None):
    items = "".join(f'<li><a href="{h}">{t}<small>{s}</small></a></li>' for h, t, s in GUIDES if h != skip)
    return f'<h2>Poradniki i zestawienia</h2><ul class="links">{items}</ul>'


TIPS = """<ul>
<li><strong>Porównuj tę samą kaloryczność.</strong> Cena diety rośnie razem z liczbą kalorii, więc oferta „od” bywa liczona dla najniższej kaloryczności.</li>
<li><strong>Licz cenę za 1000 kcal,</strong> gdy oferty mają różne kaloryczności. To jedyny uczciwy wspólny mianownik.</li>
<li><strong>Sprawdź, co obejmuje kod rabatowy.</strong> W części cateringów rabat nie obejmuje dopłat, np. za wybór menu lub dostawę, więc „-30%” nie zawsze obniża całą cenę o 30%.</li>
<li><strong>Zwróć uwagę na minimalną długość zamówienia.</strong> Wyższe rabaty często obowiązują dopiero od 20 lub 30 dni.</li>
<li><strong>Doliczaj dostawę.</strong> Część marek podaje cenę diety bez dostawy i dolicza ją osobno, np. 8 zł za dzień. Przy 20 dniach to 160 zł różnicy.</li>
<li><strong>Policz weekendy.</strong> Nie każdy catering dowozi w sobotę i niedzielę, a część dolicza za to dodatkową opłatę.</li>
<li><strong>Wybór menu zwykle kosztuje więcej</strong> niż dieta ze stałym jadłospisem. Jeśli nie zależy Ci na wybieraniu dań, dieta stała jest tańsza.</li>
</ul>"""


# ---------------------------------------------------------------- strony
def page_home():
    s = stats()
    cheapest = PRICED[0] if PRICED else None
    faq = []
    if cheapest:
        faq.append(("Który catering dietetyczny jest najtańszy?",
                    f"W naszym zestawieniu z {UPDATED_TXT} najniższą cenę katalogową za dzień z dostawą przy {int(cheapest['kcal'])} kcal ma "
                    f"{esc(cheapest['brand'])}: {zl(cheapest['price'])}"
                    f"{' (sama cena diety, bo marka nie podaje na stronie kosztu dostawy)' if cheapest['fee'] is None else ''}. "
                    "Ceny po kodach rabatowych mogą zmienić tę kolejność."))
    if s:
        faq.append(("Ile kosztuje catering dietetyczny miesięcznie?",
                    f"Przy 2000 kcal ceny katalogowe w zestawieniu wynoszą od {zl(s['min'])} do {zl(s['max'])} za dzień. "
                    f"Za 20 dni to od {zl(s['min']*20)} do {zl(s['max']*20)}, przed rabatami."))
    faq += [
        ("Czy firmy płacą za miejsce w zestawieniu?",
         "Nie. Kolejność wynika wyłącznie z ceny podanej w oficjalnym cenniku marki. Zasady opisujemy w <a href=\"/metodologia/\">metodologii</a>."),
        ("Skąd bierzecie ceny?",
         "Z oficjalnych cenników na stronach marek. Przy każdej marce podajemy link do cennika i datę sprawdzenia."),
        ("Dlaczego cena po kodzie bywa wyższa, niż wynika z procentu rabatu?",
         "Bo część cateringów nie obejmuje rabatem wszystkich składników ceny, np. dopłaty za wybór menu albo dostawy."),
    ]
    title = "Najtańszy catering dietetyczny 2026 – porównanie cen"
    desc = ("Ceny cateringów dietetycznych za dzień w jednym miejscu: ta sama kaloryczność, cena za 1000 kcal, "
            "wybór menu i weekendy. Przy każdej liczbie link do oficjalnego cennika.")
    body = f"""
<section class="hero">
<div><h1>Najtańszy catering dietetyczny</h1>
<p class="lede">Porównujemy ceny diet pudełkowych za jeden dzień przy tej samej kaloryczności. Przy każdej liczbie znajdziesz link do cennika, z którego pochodzi.</p></div>
<div>{tags(PRICED)}</div>
</section>
<h2 id="ceny">Ceny cateringów dietetycznych za dzień</h2>
<p>Zestawienie obejmuje ceny katalogowe, czyli przed kodami rabatowymi, razem z opłatą za dostawę. Kolejność ustala wyłącznie cena za dzień przy 2000 kcal. Warunki ceny, np. długość zamówienia, podajemy pod nazwą marki.</p>
{price_table(PRICED)}
<h2>Jak liczymy cenę</h2>
<p class="formula">cena za 1000 kcal = cena za dzień ÷ kaloryczność × 1000</p>
<p>Dzięki temu porównasz diety o różnej kaloryczności. Ceny po kodach rabatowych dodajemy tylko wtedy, gdy kod i jego warunki da się potwierdzić na oficjalnej stronie marki. Szczegóły w <a href="/metodologia/">metodologii</a>.</p>
<h2>Jak zapłacić mniej za catering dietetyczny</h2>
{TIPS}
{guides_block()}
{faq_html(faq)}
"""
    schema = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE + "/", "inLanguage": "pl-PL"},
        {"@context": "https://schema.org", "@type": "Organization", "name": PUB.get("full_name") or PUB["name"], "url": SITE + "/"},
        faq_schema(faq)]
    if PRICED:
        schema.append(itemlist_schema(PRICED, "Ceny cateringów dietetycznych za dzień"))
    return "/", title, desc, body, schema, None


def page_najtansza():
    path, name = "/najtansza-dieta-pudelkowa/", "Najtańsza dieta pudełkowa"
    title = "Najtańsza dieta pudełkowa 2026 – ceny za 1000 kcal"
    desc = ("Która dieta pudełkowa jest najtańsza? Porównanie cen za 1000 kcal na podstawie oficjalnych cenników "
            "oraz koszt 20 i 30 dni.")
    rows20 = ""
    if PRICED:
        lines = "".join(f"<li>{esc(r['brand'])}: {zl(r['price']*20)} za 20 dni, {zl(r['price']*30)} za 30 dni{' (bez kosztu dostawy, którego marka nie podaje)' if r['fee'] is None else ''}</li>" for r in PRICED[:3])
        rows20 = f"<h2>Ile zapłacisz za 20 i 30 dni</h2><p>Trzy najniższe ceny katalogowe za dzień, przemnożone przez liczbę dni, przed rabatami:</p><ul>{lines}</ul>"
    faq = [
        ("Jaka jest najtańsza dieta pudełkowa?",
         (f"Według cen za 1000 kcal z {UPDATED_TXT} najtańsza jest oferta {esc(BY1000[0]['brand'])}: {zl(BY1000[0]['per1000'])} za 1000 kcal."
          if BY1000 else "Tabela pojawi się po weryfikacji cenników.")),
        ("Czy najtańsza dieta pudełkowa jest gorsza?",
         "Cena nie mówi nic o smaku. Mówi za to, ile płacisz za kalorie i jakie dodatki są w cenie: wybór menu, weekendy, dostawa."),
    ]
    body = f"""
<header class="page-head"><h1>{name}</h1>
<p class="lede">Najtańsza dieta pudełkowa to ta, która kosztuje najmniej za tę samą liczbę kalorii. Dlatego tę tabelę układamy według ceny za 1000 kcal.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
{price_table(BY1000, mode="per1000")}
<h2>Na co uważać przy najtańszej ofercie</h2>
{TIPS}
{rows20}
{guides_block(path)}
{faq_html(faq)}
"""
    schema = [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)]
    if BY1000:
        schema.append(itemlist_schema(BY1000, "Najtańsza dieta pudełkowa – cena za 1000 kcal"))
    return path, title, desc, body, schema, [name]


def page_ranking():
    path, name = "/ranking-cateringow-dietetycznych/", "Ranking cateringów dietetycznych 2026"
    title = "Ranking cateringów dietetycznych 2026 – ceny za dzień"
    desc = ("Ranking cateringów dietetycznych i diet pudełkowych według ceny za dzień przy 2000 kcal. "
            "Jedno sprawdzalne kryterium, źródło przy każdej cenie, bez płatnych miejsc.")
    faq = [
        ("Według czego układacie ranking?",
         "Według ceny katalogowej za jeden dzień diety przy 2000 kcal, razem z dostawą. To kryterium, które każdy może sprawdzić w cenniku marki."),
        ("Czy firmy mogą kupić wyższe miejsce?", "Nie. Pozycje nie są sprzedawane."),
        ("Jak często aktualizujecie ranking?",
         f"Ceny sprawdzamy w oficjalnych cennikach. Data ostatniej aktualizacji: {UPDATED_TXT}."),
    ]
    body = f"""
<header class="page-head"><h1>{name}</h1>
<p class="lede">Ranking diet pudełkowych układamy według jednego kryterium: ceny katalogowej za dzień przy 2000 kcal, razem z dostawą. Nie oceniamy smaku, bo tego nie da się uczciwie zmierzyć w tabeli.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
{price_table(PRICED)}
<h2>Dlaczego tylko cena</h2>
<p>Oceny „za smak” czy „za jakość” w rankingach są zwykle subiektywne albo nie wiadomo, skąd się biorą. Cena za dzień przy tej samej kaloryczności to liczba, którą sprawdzisz w kilka sekund w cenniku marki. Pozostałe cechy, takie jak wybór menu i dostawy w weekendy, pokazujemy obok, żebyś sam zdecydował, ile są dla Ciebie warte.</p>
<h2>Co jeszcze sprawdzić przed zamówieniem</h2>
{feature_table(ROWS)}
{guides_block(path)}
{faq_html(faq)}
"""
    schema = [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)]
    if PRICED:
        schema.append(itemlist_schema(PRICED, name))
    return path, title, desc, body, schema, ["Ranking"]


def page_najlepszy():
    path, name = "/najlepszy-catering-dietetyczny/", "Najlepszy catering dietetyczny"
    title = "Najlepszy catering dietetyczny – jak wybrać dla siebie"
    desc = ("Jak wybrać najlepszy catering dietetyczny: dostawa pod Twój adres, rodzaj diety, wybór menu, weekendy i cena za dzień. "
            "Porównanie cech na podstawie oficjalnych stron marek.")
    faq = [
        ("Który catering dietetyczny jest najlepszy?",
         "Nie ma jednego najlepszego dla wszystkich. Najlepszy jest ten, który dowozi pod Twój adres, ma Twoją dietę i mieści się w budżecie."),
        ("Czy warto dopłacić do wyboru menu?",
         "Jeśli często rezygnujesz z dań albo masz wiele nielubianych produktów, tak. Jeśli jesz wszystko, dieta stała zwykle wyjdzie taniej."),
    ]
    body = f"""
<header class="page-head"><h1>{name}: jak wybrać</h1>
<p class="lede">Nie ma jednego najlepszego cateringu dla wszystkich. Najlepszy to ten, który dowozi pod Twój adres, ma Twoją dietę i mieści się w budżecie. Poniżej porównanie cech, które da się sprawdzić.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
<div class="cols">
<div><h3>Dostawa pod Twój adres</h3><p>Zacznij od sprawdzenia zasięgu. Ogólnopolskie marki dowożą do tysięcy miejscowości, lokalne często tylko do jednego miasta i okolic.</p></div>
<div><h3>Rodzaj diety</h3><p>Keto, wege, niski indeks glikemiczny czy dieta bez laktozy nie są dostępne wszędzie. Sprawdź listę diet, zanim porównasz ceny.</p></div>
<div><h3>Wybór menu</h3><p>Pozwala wymieniać dania na inne z listy. Zwykle kosztuje więcej niż dieta ze stałym jadłospisem.</p></div>
<div><h3>Weekendy i godziny dostaw</h3><p>Jeśli jesz w domu w sobotę i niedzielę, sprawdź, czy catering w ogóle dowozi w weekendy i czy dolicza za to opłatę.</p></div>
</div>
<h2>Porównanie cech</h2>
{feature_table(ROWS)}
<h2>Porównanie cen</h2>
{price_table(PRICED)}
{guides_block(path)}
{faq_html(faq)}
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)], [name]


def page_menu():
    path, name = "/dieta-pudelkowa-z-wyborem-menu/", "Dieta pudełkowa z wyborem menu"
    title = "Dieta pudełkowa z wyborem menu – kto ją ma i ile kosztuje"
    desc = ("Catering dietetyczny z wyborem menu: które marki pozwalają wybierać dania i ile kosztuje dzień "
            "takiej diety według oficjalnych cenników.")
    with_menu = [r for r in ROWS if r["menu"] is True]
    priced = sorted([r for r in with_menu if r["menu_price"]], key=lambda r: r["menu_price"])
    lst = "".join(f'<li>{esc(r["brand"])}' + (f': {zl(r["menu_price"])} za dzień' if r["menu_price"] else "") + "</li>" for r in (priced + [r for r in with_menu if not r["menu_price"]]))
    listing = (f"<p>Wybór menu oferują w naszym zestawieniu:</p><ul>{lst}</ul>" if with_menu else
               '<p class="empty">Lista pojawi się po weryfikacji ofert w oficjalnych cennikach.</p>')
    faq = [
        ("Co to jest dieta pudełkowa z wyborem menu?",
         "To dieta, w której zamiast stałego jadłospisu wybierasz dania z listy, zwykle w aplikacji lub panelu klienta, z wyprzedzeniem kilku dni."),
        ("Czy wybór menu jest droższy?", "Zwykle tak. Dopłata zależy od marki i liczby posiłków, które chcesz wybierać."),
    ]
    body = f"""
<header class="page-head"><h1>{name}</h1>
<p class="lede">W diecie z wyborem menu sam decydujesz, co trafi do pudełek. Płacisz za to zwykle więcej niż za dietę ze stałym jadłospisem.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
<h2>Kto oferuje wybór menu</h2>
{listing}
<h2>Kiedy warto dopłacić</h2>
<ul>
<li>Masz kilka produktów, których nie jesz, a dieta stała regularnie je zawiera.</li>
<li>Chcesz kontrolować makroskładniki konkretnych posiłków.</li>
<li>Szybko nudzi Ci się jadłospis i przerywasz zamówienia.</li>
</ul>
<p>Jeśli jesz praktycznie wszystko, dieta stała da Ci ten sam efekt za mniej.</p>
{guides_block(path)}
{faq_html(faq)}
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)], [name]


def page_cost():
    path, name = "/ile-kosztuje-catering-dietetyczny/", "Ile kosztuje catering dietetyczny"
    title = "Ile kosztuje catering dietetyczny w 2026? Ceny za dzień i miesiąc"
    desc = ("Ile kosztuje catering dietetyczny: cena za dzień przy 2000 kcal, koszt 20 i 30 dni oraz od czego zależy cena. "
            "Dane z oficjalnych cenników.")
    s = stats()
    if s:
        summary = (f"<p>Przy 2000 kcal ceny katalogowe w naszym zestawieniu ({s['n']} marek, stan na {UPDATED_TXT}) wynoszą "
                   f"od <strong>{zl(s['min'])}</strong> do <strong>{zl(s['max'])}</strong> za dzień. Mediana to {zl(s['med'])}.</p>"
                   f"<ul><li>20 dni: od {zl(s['min']*20)} do {zl(s['max']*20)}</li>"
                   f"<li>30 dni: od {zl(s['min']*30)} do {zl(s['max']*30)}</li></ul>"
                   "<p>To ceny przed kodami rabatowymi. Rabaty na pierwsze zamówienie lub dłuższe okresy potrafią je wyraźnie obniżyć.</p>")
    else:
        summary = '<p class="empty">Przedziały cen pojawią się po weryfikacji cenników.</p>'
    faq = [
        ("Ile kosztuje catering dietetyczny za dzień?",
         (f"Przy 2000 kcal od {zl(s['min'])} do {zl(s['max'])} według cen katalogowych z {UPDATED_TXT}." if s else
          "Zależy od marki i kaloryczności. Aktualne przedziały publikujemy po weryfikacji cenników.")),
        ("Od czego zależy cena diety pudełkowej?",
         "Od kaloryczności, rodzaju diety, wyboru menu, długości zamówienia, dostaw w weekendy i aktualnych rabatów."),
    ]
    body = f"""
<header class="page-head"><h1>Ile kosztuje catering dietetyczny w 2026?</h1>
<p class="lede">Cena diety pudełkowej zależy przede wszystkim od kaloryczności i tego, czy wybierasz dania sam. Poniżej przedziały cen z oficjalnych cenników.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
<h2>Cena za dzień, 20 i 30 dni</h2>
{summary}
<h2>Od czego zależy cena</h2>
<ul>
<li><strong>Kaloryczność:</strong> im więcej kcal, tym wyższa cena dnia.</li>
<li><strong>Rodzaj diety:</strong> diety specjalistyczne bywają droższe od standardowej.</li>
<li><strong>Wybór menu:</strong> zwykle droższy niż stały jadłospis.</li>
<li><strong>Długość zamówienia:</strong> rabaty często rosną od 20 lub 30 dni.</li>
<li><strong>Weekendy i dostawa:</strong> część marek dolicza opłaty albo nie dowozi w weekendy.</li>
</ul>
<h2>Pełne zestawienie cen</h2>
{price_table(PRICED)}
{guides_block(path)}
{faq_html(faq)}
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)], [name]


def page_codes():
    path, name = "/kody-rabatowe/", "Kody rabatowe na catering dietetyczny"
    title = "Kody rabatowe na catering dietetyczny – tylko sprawdzone"
    desc = ("Aktualne promocje cateringów dietetycznych ogłoszone na oficjalnych stronach marek, z warunkami. "
            "Jak działają kody i dlaczego rabat nie zawsze obejmuje całą cenę.")
    promos = [r for r in ROWS if r["promo"]]
    if promos:
        items = "".join(f'<li><strong>{esc(r["brand"])}:</strong> {esc(str(r["promo"]))} '
                        f'<span class="src">(źródło: <a href="{esc(r["url"] or r["src"])}" rel="nofollow noopener">strona marki</a>, {esc(r["accessed"])})</span></li>'
                        for r in promos)
        listing = f"<ul>{items}</ul>"
    else:
        listing = '<p class="empty">Nie publikujemy kodów, których nie da się potwierdzić na oficjalnej stronie marki. Lista pojawi się po weryfikacji.</p>'
    faq = [
        ("Skąd pochodzą kody?", "Wyłącznie z oficjalnych stron marek. Nie przepisujemy kodów z serwisów kuponowych."),
        ("Dlaczego kod nie obniża ceny o pełny procent?",
         "Bo w części cateringów rabat nie obejmuje dopłat, np. za wybór menu lub dostawę. Sprawdź regulamin promocji."),
    ]
    body = f"""
<header class="page-head"><h1>{name}</h1>
<p class="lede">Publikujemy wyłącznie promocje ogłoszone na oficjalnych stronach marek, razem z warunkami i datą sprawdzenia.</p>
<p class="updated">Aktualizacja: {UPDATED_TXT}</p></header>
<h2>Aktualne promocje</h2>
{listing}
<h2>Jak działają kody na catering</h2>
<ul>
<li>Najwyższe rabaty zwykle obowiązują na pierwsze zamówienie.</li>
<li>Wiele kodów ma próg długości zamówienia, np. 20 lub 30 dni.</li>
<li>Rabat nie zawsze obejmuje dopłaty, np. za wybór menu lub dostawę.</li>
<li>Kody z reguły się nie łączą: działa jeden kod na zamówienie.</li>
</ul>
{guides_block(path)}
{faq_html(faq)}
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name), faq_schema(faq)], ["Kody rabatowe"]


def page_method():
    path, name = "/metodologia/", "Metodologia"
    title = "Metodologia – jak porównujemy ceny cateringów"
    desc = "Skąd bierzemy ceny, jak ustalamy kolejność w zestawieniach i jak często aktualizujemy dane."
    body = f"""
<header class="page-head"><h1>Jak porównujemy ceny</h1>
<p class="lede">Kolejność w zestawieniach ustala jedno kryterium, które możesz sam sprawdzić. Poniżej wszystkie zasady.</p></header>
<h2>Źródła danych</h2>
<p>Ceny bierzemy wyłącznie z oficjalnych cenników na stronach marek. Przy każdej marce podajemy link do cennika i datę sprawdzenia. Jeśli liczby nie da się potwierdzić u źródła, nie publikujemy jej.</p>
<h2>Główne parametry decydujące o kolejności</h2>
<ul>
<li><strong>Ranking i strona główna:</strong> cena katalogowa za jeden dzień diety przy 2000 kcal, powiększona o opłatę za dostawę, jeśli marka ją pobiera. Od najniższej.</li><li>Gdy marka nie podaje opłaty za dostawę, liczymy samą cenę diety i zaznaczamy to w tabeli.</li><li>Bierzemy cenę diety podstawowej marki. Jeśli cena zależy od długości zamówienia, podajemy warunek pod nazwą marki.</li>
<li><strong>Najtańsza dieta pudełkowa:</strong> cena za 1000 kcal, od najniższej.</li>
<li>Pozostałe cechy, takie jak wybór menu, dostawy w weekendy, zasięg i rodzaje diet, pokazujemy informacyjnie. Nie wpływają na kolejność.</li>
</ul>
<p class="formula">cena za 1000 kcal = cena za dzień ÷ kaloryczność × 1000</p>
<h2>Niezależność</h2>
<p>Miejsca w zestawieniach nie są sprzedawane i marki nie mają wpływu na kolejność. Jeśli w przyszłości część linków będzie linkami partnerskimi, za które możemy otrzymać prowizję, oznaczymy je przy linku i nie zmieni to kolejności ani cen.</p>
<h2>Aktualizacje i błędy</h2>
<p>Ostatnia aktualizacja danych: {UPDATED_TXT}. Cateringi często zmieniają ceny i promocje. Jeśli zauważysz nieaktualną liczbę, napisz do nas. Dane kontaktowe znajdziesz na stronie <a href="/o-nas/">O nas</a>.</p>
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name)], [name]


def page_about():
    path, name = "/o-nas/", "O nas"
    title = "O nas – najtanszycatering.pl"
    desc = "Kto prowadzi najtanszycatering.pl, jak się z nami skontaktować i jakie mamy powiązania z branżą."
    disclosure = CONFIG.get("disclosure") or ""
    body = f"""
<header class="page-head"><h1>O nas</h1>
<p class="lede">najtanszycatering.pl porównuje ceny cateringów dietetycznych na podstawie oficjalnych cenników. Chodzi o jedno: żebyś szybko sprawdził, ile naprawdę zapłacisz za dzień diety.</p></header>
<h2>Wydawca i kontakt</h2>
{publisher_lines()}
{f"<h2>Powiązania z branżą</h2><p>{esc(disclosure)}</p>" if disclosure else ""}
<h2>Jak powstają zestawienia</h2>
<p>Zasady opisujemy w <a href="/metodologia/">metodologii</a>.</p>
"""
    return path, title, desc, body, [webpage_schema(path, title, desc), crumbs_schema(path, name)], [name]


def page_privacy():
    path, name = "/polityka-prywatnosci/", "Polityka prywatności"
    title = "Polityka prywatności – najtanszycatering.pl"
    desc = "Jakie dane przetwarzamy na najtanszycatering.pl."
    body = f"""
<header class="page-head"><h1>Polityka prywatności</h1></header>
<h2>Administrator</h2>
{publisher_lines()}
<h2>Pliki cookies i analityka</h2>
<p>Strona nie używa plików cookies ani narzędzi analitycznych, które śledzą odwiedzających. Jeśli to się zmieni, zaktualizujemy tę stronę i poprosimy o zgodę tam, gdzie wymaga tego prawo.</p>
<h2>Logi serwera</h2>
<p>Dostawca hostingu, na którym działa strona, może automatycznie zapisywać techniczne dane o połączeniu, takie jak adres IP, data i godzina wizyty oraz typ przeglądarki. Służą one zapewnieniu działania i bezpieczeństwa strony.</p>
<h2>Linki do stron cateringów</h2>
<p>Po przejściu na stronę cateringu obowiązuje polityka prywatności danej marki.</p>
<h2>Kontakt</h2>
<p>W sprawach danych osobowych napisz do nas na adres podany wyżej.</p>
<p class="updated">Obowiązuje od: {UPDATED_TXT}</p>
"""
    return path, title, desc, body, [webpage_schema(path, title, desc)], [name]


PAGES = [page_home, page_najtansza, page_ranking, page_najlepszy, page_menu, page_cost, page_codes,
         page_method, page_about, page_privacy]


# ---------------------------------------------------------------- build
def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    urls = []
    for fn in PAGES:
        path, title, desc, body, schema, crumbs = fn()
        out = DIST / path.strip("/") / "index.html" if path != "/" else DIST / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(layout(path, title, desc, body, schema, crumbs), encoding="utf-8")
        urls.append(path)
    nf = layout("/404.html", "Nie ma takiej strony – najtanszycatering.pl", "Strona nie istnieje.",
                '<header class="page-head"><h1>Nie ma takiej strony</h1><p class="lede">Adres jest błędny albo strona została przeniesiona. '
                'Zacznij od <a href="/">porównania cen</a>.</p></header>', robots="noindex")
    (DIST / "404.html").write_text(nf, encoding="utf-8")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in urls:
        sm.append(f"<url><loc>{SITE}{p}</loc><lastmod>{UPDATED_ISO}</lastmod></url>")
    sm.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    (DIST / "CNAME").write_text("najtanszycatering.pl\n", encoding="utf-8")
    (DIST / ".nojekyll").write_text("nojekyll\n", encoding="utf-8")
    print(f"Zbudowano {len(urls)} stron, {len(PRICED)} marek z ceną, {len(ROWS)} marek łącznie -> {DIST}")


if __name__ == "__main__":
    build()
