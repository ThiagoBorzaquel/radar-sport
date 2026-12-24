#!/usr/bin/env python3
"""Radar Sport: coleta só fontes públicas e devolve um dicionário (collect_data).
Jogos, tabelas e notícias: API pública da ESPN | Mercado: Yahoo Finance (gráfico público) | Notícias: RSS e Google News."""
import json, re, time, email.utils, datetime as dt, urllib.request, urllib.parse as up, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
UTC = dt.timezone.utc
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarSport/1.0)"}
BASE = "https://site.api.espn.com/apis"
def get(u, tries=3):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read()
        except Exception:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))
J = lambda u: json.loads(get(u))

# id ESPN, nome, esporte, país/região, tem tabela?
LEAGUES = [("bra.1","Brasileirão Série A","futebol","Brasil",1),("bra.2","Brasileirão Série B","futebol","Brasil",1),("bra.copa_do_brazil","Copa do Brasil","futebol","Brasil",0),
 ("conmebol.libertadores","Libertadores","futebol","América do Sul",1),("conmebol.sudamericana","Sul-Americana","futebol","América do Sul",1),
 ("uefa.champions","Champions League","futebol","Europa",1),("uefa.europa","Europa League","futebol","Europa",1),("uefa.europa.conf","Conference League","futebol","Europa",1),
 ("eng.1","Premier League","futebol","Inglaterra",1),("eng.fa","FA Cup","futebol","Inglaterra",0),("esp.1","La Liga","futebol","Espanha",1),("ita.1","Serie A","futebol","Itália",1),
 ("ger.1","Bundesliga","futebol","Alemanha",1),("fra.1","Ligue 1","futebol","França",1),("por.1","Liga Portugal","futebol","Portugal",1),("ned.1","Eredivisie","futebol","Holanda",1),
 ("arg.1","Liga Argentina","futebol","Argentina",1),("mex.1","Liga MX","futebol","México",1),("usa.1","MLS","futebol","EUA",1),
 ("fifa.world","Copa do Mundo","futebol","Mundo",1),("fifa.worldq.conmebol","Eliminatórias Sul-Americanas","futebol","América do Sul",1),("uefa.euro","Eurocopa","futebol","Europa",1),
 ("conmebol.america","Copa América","futebol","América do Sul",1),("uefa.nations","Nations League","futebol","Europa",1),("fifa.friendly","Amistosos de seleções","futebol","Mundo",0),
 ("fifa.cwc","Mundial de Clubes","futebol","Mundo",0),("fifa.wwc","Copa do Mundo Feminina","futebol","Mundo",1),
 ("nba","NBA","basquete","EUA",1),("wnba","WNBA","basquete","EUA",1),("nfl","NFL","nfl","EUA",1),("atp","ATP","tenis","Mundo",0),("wta","WTA","tenis","Mundo",0),
 ("f1","Fórmula 1","f1","Mundo",1),("ufc","UFC","mma","Mundo",0),("nhl","NHL","nhl","EUA",1),("mlb","MLB","mlb","EUA",1)]
PATH = dict(futebol="soccer", basquete="basketball", nfl="football", tenis="tennis", f1="racing", mma="mma", nhl="hockey", mlb="baseball")
KIND = dict(tenis="tennis", f1="f1", mma="mma")

def side(x):
    t = x.get("team") or {}
    return dict(n=t.get("shortDisplayName") or t.get("displayName") or "?", a=t.get("abbreviation"), l=t.get("logo"), sc=x.get("score"), w=x.get("winner"))
def team_events(js, lg):
    out = []
    for e in js.get("events", []):
        c = (e.get("competitions") or [{}])[0]; st = (c.get("status") or e.get("status") or {}).get("type", {}); cps = c.get("competitors", [])
        h = next((x for x in cps if x.get("homeAway") == "home"), None); a = next((x for x in cps if x.get("homeAway") == "away"), None)
        if not (h and a):
            if len(cps) < 2: continue
            h, a = cps[0], cps[1]
        note = ((c.get("notes") or [{}])[0].get("headline")) if c.get("notes") else None
        out.append(dict(id=e["id"], lg=lg, d=e["date"], s=st.get("state"), st=st.get("shortDetail") or st.get("detail"), h=side(h), a=side(a), v=(c.get("venue") or {}).get("fullName"), note=note))
    return out
def tennis_events(js, lg):
    out = []
    for e in js.get("events", []):
        for g in e.get("groupings", []):
            gp = (g.get("grouping") or {}).get("displayName")
            for c in g.get("competitions", []):
                st = (c.get("status") or {}).get("type", {}); cps = c.get("competitors", [])
                if len(cps) < 2: continue
                def sd(x):
                    ath = x.get("athlete") or {}; ls = x.get("linescores") or []
                    return dict(n=ath.get("shortName") or ath.get("displayName") or "?", sc="-".join(str(int(l["value"])) for l in ls if l.get("value") is not None), w=x.get("winner"))
                out.append(dict(id=str(c.get("id")), lg=lg, d=c.get("date") or c.get("startDate") or e.get("date"), s=st.get("state"), st=st.get("shortDetail"), ev=e.get("name"), rd=(c.get("round") or {}).get("displayName"), gp=gp, h=sd(cps[0]), a=sd(cps[1])))
    return out
def f1_events(js, lg):
    out = []
    for e in js.get("events", []):
        cs = e.get("competitions", []); st = (e.get("status") or {}).get("type", {}); tp = lambda c: c.get("type") or {}
        ses = [dict(t=tp(c).get("abbreviation") or tp(c).get("text"), d=c.get("date"), s=((c.get("status") or {}).get("type") or {}).get("state")) for c in cs]
        race = next((c for c in cs if tp(c).get("abbreviation") == "Race"), None); pod = []
        if race and ((race.get("status") or {}).get("type") or {}).get("completed"):
            pod = [(x.get("athlete") or {}).get("displayName") for x in sorted(race.get("competitors", []), key=lambda x: int(x.get("order") or 99))[:3]]
        out.append(dict(id=e["id"], lg=lg, d=e["date"], s=st.get("state"), st=st.get("shortDetail"), ev=e.get("name"), v=(e.get("circuit") or {}).get("fullName"), ses=ses, pod=[p for p in pod if p]))
    return out
def mma_events(js, lg):
    out = []
    for e in js.get("events", []):
        st = (e.get("status") or {}).get("type", {}); fights = []
        for c in (e.get("competitions") or [])[::-1][:8]:
            cps = c.get("competitors", [])
            if len(cps) < 2: continue
            nm = lambda x: (x.get("athlete") or {}).get("shortName") or (x.get("athlete") or {}).get("displayName") or "?"
            fights.append(dict(a=nm(cps[0]), b=nm(cps[1]), w="a" if cps[0].get("winner") else "b" if cps[1].get("winner") else None))
        out.append(dict(id=e["id"], lg=lg, d=e["date"], s=st.get("state"), st=st.get("shortDetail"), ev=e.get("name"), v=((e.get("venues") or [{}])[0].get("fullName")), fights=fights))
    return out
PARSE = dict(tennis=tennis_events, f1=f1_events, mma=mma_events)

def scoreboard(L):
    lid, name, sp, cty, std = L; kind = KIND.get(sp, "team"); t = dt.date.today()
    q = f"?dates={(t - dt.timedelta(days=1)):%Y%m%d}-{(t + dt.timedelta(days=6)):%Y%m%d}&limit=300" if kind == "team" else ""
    try:
        js = J(f"{BASE}/site/v2/sports/{PATH[sp]}/{lid}/scoreboard{q}")
    except Exception as e:
        print("erro scoreboard", lid, e); return [], None
    ev = PARSE.get(kind, team_events)(js, lid); now = dt.datetime.now(UTC)
    def dist(m):
        try: return abs((dt.datetime.fromisoformat(m["d"].replace("Z", "+00:00")) - now).total_seconds())
        except Exception: return 9e9
    if len(ev) > 60: ev = sorted(ev, key=dist)[:60]
    cal = None
    if kind != "team":
        c = ((js.get("leagues") or [{}])[0].get("calendar")) or []
        cal = [dict(n=x.get("label"), s=x.get("startDate"), e=x.get("endDate")) for x in c if isinstance(x, dict) and x.get("startDate")]
        cal = [x for x in cal if (x["e"] or x["s"]) >= now.strftime("%Y-%m-%dT")][:10]
    return ev, cal

def standings(L):
    lid, name, sp, cty, std = L
    try:
        js = J(f"{BASE}/v2/sports/{PATH[sp]}/{lid}/standings"); groups = []
        for ch in (js.get("children") or [js]):
            ent = (ch.get("standings") or {}).get("entries") or []; rows = []
            for i, e in enumerate(ent):
                m = {s.get("name"): s.get("value") for s in e.get("stats", [])}; t = e.get("team") or e.get("athlete") or {}
                g = lambda *k: next((m[x] for x in k if m.get(x) is not None), None)
                rows.append(dict(r=int(g("rank") or i + 1), t=t.get("shortDisplayName") or t.get("displayName") or "?", lg=(t.get("logos") or [{}])[0].get("href") if t.get("logos") else t.get("logo"),
                                 gp=g("gamesPlayed"), w=g("wins"), d=g("ties", "draws"), l=g("losses"), pts=g("points"), gd=g("pointDifferential", "pointsDiff"), pct=g("winPercent"), gb=g("gamesBehind")))
            rows.sort(key=lambda r: r["r"])
            if rows: groups.append(dict(n=ch.get("name") or "", rows=rows[:30]))
        return lid, groups
    except Exception as e:
        print("erro tabela", lid, e); return lid, []

# ---------- Mercado ----------
G = [("Clubes listados", [("MANU","Manchester United"),("JUVE.MI","Juventus"),("BVB.DE","Borussia Dortmund"),("ASR.MI","AS Roma"),("SSL.MI","Lazio"),("CCP.L","Celtic"),("AJAX.AS","Ajax"),("SLBEN.LS","Benfica"),("SCP.LS","Sporting CP"),("FCP.LS","FC Porto"),("OLG.PA","Olympique Lyonnais")]),
 ("Ligas, mídia e direitos", [("FWONK","Liberty Media (Fórmula 1)"),("TKO","TKO (UFC e WWE)"),("DIS","Disney (ESPN)"),("FOXA","Fox"),("WBD","Warner Bros. Discovery"),("CMCSA","Comcast"),("MSGS","MSG Sports"),("BATRA","Atlanta Braves Holdings"),("LYV","Live Nation")]),
 ("Marcas esportivas", [("NKE","Nike"),("ADS.DE","Adidas"),("PUM.DE","Puma"),("UAA","Under Armour"),("SBFG3.SA","Grupo SBF (Centauro)")]),
 ("Apostas e dados esportivos", [("DKNG","DraftKings"),("FLUT","Flutter"),("ENT.L","Entain"),("SRAD","Sportradar"),("GENI","Genius Sports")]),
 ("ETFs temáticos", [("BETZ","ETF Apostas e iGaming (BETZ)"),("ESPO","ETF Games e eSports (ESPO)"),("HERO","ETF Games e eSports (HERO)"),("PEJ","ETF Lazer e Entretenimento (PEJ)")]),
 ("Referência", [("^GSPC","S&P 500"),("^BVSP","Ibovespa"),("BRL=X","Dólar (USD/BRL)")])]
def quote(a):
    s, n, g = a
    try:
        r = J("https://query1.finance.yahoo.com/v8/finance/chart/" + up.quote(s) + "?range=1mo&interval=1d")["chart"]["result"][0]
        cl = [c for c in r["indicators"]["quote"][0]["close"] if c is not None]
        return dict(sym=s, name=n, group=g, price=round(r["meta"]["regularMarketPrice"], 4), p1d=(cl[-1] / cl[-2] - 1) * 100, p1m=(cl[-1] / cl[0] - 1) * 100, spark=[round(c, 3) for c in cl[-22:]], cur=r["meta"].get("currency"))
    except Exception as e: print("erro", s, e)

# ---------- Notícias ----------
def gn(q, lang):
    h = {"pt": ("pt-BR", "BR", "BR:pt-419"), "en": ("en-US", "US", "US:en")}[lang]
    return f"https://news.google.com/rss/search?q={up.quote_plus(q + ' when:2d')}&hl={h[0]}&gl={h[1]}&ceid={h[2]}"
FEEDS = [(gn("Brasileirão OR Libertadores OR Copa do Brasil OR seleção brasileira", "pt"), "Google News Futebol", "futebol", "pt"), (gn("futebol europeu OR Champions League OR Premier League OR La Liga", "pt"), "Google News Futebol", "futebol", "pt"),
 (gn("NBA OR basquete", "pt"), "Google News Basquete", "basquete", "pt"), (gn("NFL OR Super Bowl", "pt"), "Google News NFL", "nfl", "pt"), (gn("tênis OR Grand Slam OR ATP OR WTA", "pt"), "Google News Tênis", "tenis", "pt"),
 (gn("Fórmula 1 OR F1", "pt"), "Google News F1", "f1", "pt"), (gn("UFC OR MMA", "pt"), "Google News UFC", "mma", "pt"),
 (gn("soccer OR football transfer OR Champions League", "en"), "Google News Football", "futebol", "en"), (gn("NBA OR WNBA", "en"), "Google News NBA", "basquete", "en"), (gn("NFL", "en"), "Google News NFL", "nfl", "en"),
 (gn("tennis OR Grand Slam", "en"), "Google News Tennis", "tenis", "en"), (gn("Formula 1", "en"), "Google News F1", "f1", "en"),
 ("https://rss.uol.com.br/feed/esporte.xml", "UOL Esporte", "geral", "pt"), ("https://www.cnnbrasil.com.br/esportes/feed/", "CNN Brasil Esportes", "geral", "pt"), ("https://www.gazetaesportiva.com/feed/", "Gazeta Esportiva", "geral", "pt"),
 ("https://www.espn.com.br/espn/rss/news", "ESPN Brasil", "geral", "pt"), ("https://feeds.bbci.co.uk/sport/football/rss.xml", "BBC Sport", "futebol", "en"), ("https://feeds.bbci.co.uk/sport/formula1/rss.xml", "BBC Sport", "f1", "en"),
 ("https://feeds.bbci.co.uk/sport/tennis/rss.xml", "BBC Sport", "tenis", "en"), ("https://www.theguardian.com/football/rss", "The Guardian", "futebol", "en"), ("https://www.theguardian.com/sport/nba/rss", "The Guardian", "basquete", "en"),
 ("https://www.theguardian.com/sport/nfl/rss", "The Guardian", "nfl", "en"),
 ("https://maquinadoesporte.com.br/feed/", "Máquina do Esporte", "negocios", "pt"), ("https://www.sportspromedia.com/feed/", "SportsPro", "negocios", "en"), ("https://frontofficesports.com/feed/", "Front Office Sports", "negocios", "en"),
 ("https://www.sportico.com/feed/", "Sportico", "negocios", "en"),
 (gn('SAF OR "clube-empresa" OR "direitos de transmissão" OR "patrocínio" futebol', "pt"), "Google News Negócios", "negocios", "pt"), (gn('sports business OR "TV rights" OR sponsorship OR franchise valuation', "en"), "Google News Business", "negocios", "en"),
 (gn("apostas esportivas regulamentação OR bets Brasil mercado", "pt"), "Google News Apostas", "negocios", "pt")]
SPX = [("futebol", r"futebol|football|soccer|libertadores|champions|premier league|brasileir|la liga|serie a\b|bundesliga|ligue 1|copa do mundo|world cup|seleção"), ("basquete", r"\bnba\b|wnba|basquete|basketball"),
 ("nfl", r"\bnfl\b|super bowl"), ("tenis", r"tênis|tennis|\batp\b|\bwta\b|grand slam|roland garros|wimbledon|us open|australian open"), ("f1", r"fórmula 1|formula 1|\bf1\b|grand prix|grande prêmio"), ("mma", r"\bufc\b|\bmma\b")]
LX = [("bra.1", r"brasileir|série a\b"), ("conmebol.libertadores", r"libertadores"), ("conmebol.sudamericana", r"sul-americana|sudamericana"), ("uefa.champions", r"champions league|liga dos campeões"),
 ("uefa.europa", r"europa league|liga europa"), ("eng.1", r"premier league"), ("esp.1", r"la ?liga"), ("ita.1", r"serie a\b|calcio"), ("ger.1", r"bundesliga"), ("fra.1", r"ligue 1"), ("usa.1", r"\bmls\b|major league soccer"),
 ("fifa.world", r"world cup|copa do mundo"), ("nba", r"\bnba\b"), ("wnba", r"wnba"), ("nfl", r"\bnfl\b|super bowl"), ("atp", r"\batp\b"), ("wta", r"\bwta\b"), ("f1", r"fórmula 1|formula 1|\bf1\b"), ("ufc", r"\bufc\b")]
BX = re.compile(r"contrato|patroc|direitos de transmiss|\bSAF\b|investiment|receita|faturamento|balanço|venda d[oa]|bolsa|ações|valor de mercado|\bIPO\b|aquisição|sponsor|broadcast|tv rights|revenue|valuation|acquisition|\bstake\b|ownership|private equity|franchise|salary cap|merger|\bstock\b|\bshares\b|apostas|betting|\bbets\b|naming rights|streaming deal|dívida|debt", re.I)
SPR = [(k, re.compile(r, re.I)) for k, r in SPX]; LXR = [(k, re.compile(r, re.I)) for k, r in LX]
NS = "{http://www.w3.org/2005/Atom}"
def pdate(s):
    for f in (lambda: email.utils.parsedate_to_datetime(s).astimezone(UTC), lambda: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))):
        try:
            d = f(); return d if d.tzinfo else d.replace(tzinfo=UTC)
        except Exception: pass
def tag_news(t, base, lang):
    tags = {x for x in (base,) if x not in ("geral",)} | {k for k, r in SPR if r.search(t)} | {k for k, r in LXR if r.search(t)}
    if BX.search(t): tags.add("negocios")
    if lang == "pt": tags.add("br")
    return sorted(tags)
def feed(f):
    url, src, base, lang = f; out = []
    try:
        root = ET.fromstring(get(url))
        for it in list(root.iter("item")) + list(root.iter(NS + "entry")):
            t = (it.findtext("title") or it.findtext(NS + "title") or "").strip(); l = (it.findtext("link") or "").strip()
            if not l:
                for a in it.findall(NS + "link"):
                    if a.get("rel") in (None, "alternate"): l = a.get("href", ""); break
            d = pdate(it.findtext("pubDate") or it.findtext(NS + "published") or it.findtext(NS + "updated") or "")
            s = (it.findtext("source") or src).strip()
            if s and t.endswith(" - " + s): t = t[:-len(s) - 3]
            if t and l.startswith("http") and d: out.append(dict(title=t, url=l, source=s, lang=lang, ts=d.isoformat(), tags=tag_news(t, base, lang)))
    except Exception as e: print("erro feed", src, e)
    return out[:20]
def espn_news(L):
    lid, name, sp, cty, std = L; out = []
    try:
        for a in J(f"{BASE}/site/v2/sports/{PATH[sp]}/{lid}/news?limit=12").get("articles", []):
            u = ((a.get("links") or {}).get("web") or {}).get("href"); t = a.get("headline"); d = pdate(a.get("published") or "")
            if u and t and d: out.append(dict(title=t, url=u, source="ESPN", lang="en", ts=d.isoformat(), tags=sorted({sp, lid} | ({"negocios"} if BX.search(t) else set()))))
    except Exception as e: print("erro news", lid, e)
    return out

def collect_data():
    with ThreadPoolExecutor(10) as ex:
        sb = list(ex.map(scoreboard, LEAGUES)); st = dict(ex.map(standings, [L for L in LEAGUES if L[4]]))
        qs = [q for q in ex.map(quote, [(s, n, g) for g, L in G for s, n in L]) if q]
        fn = list(ex.map(feed, FEEDS)); en = list(ex.map(espn_news, [L for L in LEAGUES if L[4] or L[2] in ("tenis", "f1", "mma")]))
    matches = [m for ev, _ in sb for m in ev]; cal = {L[0]: c for L, (_, c) in zip(LEAGUES, sb) if c}
    news, seen = [], {}
    for lst in fn + en:
        for n in lst:
            k = re.sub(r"\W+", "", n["title"].lower())[:60]
            if k in seen: seen[k]["tags"] = sorted(set(seen[k]["tags"]) | set(n["tags"]))
            else: seen[k] = n; news.append(n)
    news.sort(key=lambda n: n["ts"], reverse=True)
    idx = []
    for g, _ in G:
        v = [q for q in qs if q["group"] == g]
        if g not in ("Referência", "ETFs temáticos") and v: idx.append(dict(name=g, p1d=sum(q["p1d"] for q in v) / len(v), p1m=sum(q["p1m"] for q in v) / len(v), n=len(v)))
    core = [q for q in qs if q["group"] not in ("Referência", "ETFs temáticos")]
    if core: idx.insert(0, dict(name="Índice Radar Sport (cesta igual peso)", p1d=sum(q["p1d"] for q in core) / len(core), p1m=sum(q["p1m"] for q in core) / len(core), n=len(core)))
    return dict(updated=dt.datetime.now(UTC).isoformat(), leagues=[dict(id=a, n=b, sp=c, cty=d, std=e) for a, b, c, d, e in LEAGUES], matches=matches, standings={k: v for k, v in st.items() if v},
                cal=cal, quotes=qs, indices=idx, news=news[:300])

if __name__ == "__main__":
    import os
    d = collect_data(); os.makedirs("data", exist_ok=True)
    json.dump(d, open("data/data.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(d["matches"]), "jogos,", len(d["quotes"]), "cotações,", len(d["news"]), "notícias,", len(d["standings"]), "tabelas")
