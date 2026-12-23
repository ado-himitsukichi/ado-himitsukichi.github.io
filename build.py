#!/usr/bin/env python3
"""Ado 非公式ワクワク秘密基地: data/timeline.json から docs/ に静的サイトを生成する。

- data/timeline.json … 年表。{date: "YYYY" | "YYYY-MM" | "YYYY-MM-DD", cat, title, note, big}
  cat: niconico / feat / cover / release / live / tieup / media / award / milestone / book
  毎月の更新では、前の月のできごとをこのファイルに足して build.py を走らせる。
  "videos": [mv.json のキー] があればその動画を、無ければタイトルの「」の曲名で mv.json を引いて表示する。
  歌ってみたは tools/merge_covers.py がニコニコ動画・YouTube の投稿から曲ごとにまとめて入れる（最初の投稿日）。
- これからの予定 … ~/knowledge-os/oshi-events.js（毎週月曜に更新される推しイベント一覧）から
  artist が Ado の行だけを docs/upcoming.js に書き出す。表示は今日以降だけを JS で絞る。
- 画像 … 画像ファイルは置かない（公式素材の複製・転載をしないため）。
  MV は data/mv.json（曲名→公式チャンネルの動画 ID）から YouTube のサムネイルを i.ytimg.com から直接表示し、MV にリンクする。
  公式 X の画像は timeline.json の "x"（ポスト URL）を X の公式埋め込みで表示する。
  動画 ID は tools/find_mv.py "曲名" で探す（@Ado1024 = UCln9P4Qm3-EAY4aiEPmRwEA の動画だけを拾う）。
  mv.json の項目: id（YouTube）, nico（sm 番号）, nico_thumb, title, kind（オリジナル / ウタ / feat / 歌ってみた / ニコニコのみ）, by（feat の作者）。
  feat. は tools/find_feat.py "作者|曲名" で作者本人のチャンネルの動画を探す。ニコニコの Ado さんの投稿は user/39170211。
非公式サイト。アフィリエイト・広告は入れない。歌詞の引用や公式素材は載せない。
"""
import html, json, os, re, shutil
from datetime import date

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs")
NAME = "Ado 非公式ワクワク秘密基地"
SITE = "https://ado-himitsukichi.github.io/"
GA = "G-EHWF25C1RB"
EVENTS_JS = os.path.expanduser("~/knowledge-os/oshi-events.js")
TODAY = date.today().isoformat()

CATS = {
    "niconico": ("ニコニコ動画", "#22a7a0"),
    "feat": ("客演・参加", "#8b5cf6"),
    "cover": ("歌ってみた", "#db2777"),
    "release": ("リリース", "#2563eb"),
    "live": ("ライブ・ツアー", "#e11d48"),
    "tieup": ("タイアップ", "#ea580c"),
    "media": ("テレビ・ラジオ", "#0891b2"),
    "award": ("受賞・記録", "#ca8a04"),
    "milestone": ("できごと", "#475569"),
    "book": ("本", "#16a34a"),
}
# 時代区分（トップのカードと時代ページ）
ERAS = [
    ("hajimari", "はじまりの部屋", "ニコニコ動画の歌ってみた〜デビュー前", "0000", "2020-10-22", "君の体温"),
    ("debut", "デビューの衝撃", "「うっせぇわ」から『狂言』まで", "2020-10-23", "2022-05-31", "うっせぇわ"),
    ("shinjidai", "新時代、世界へ", "ウタの歌声とアリーナ・紅白", "2022-06-01", "2023-12-31", "新時代"),
    ("sekai", "世界をめぐる", "国立競技場と2つのワールドツアー", "2024-01-01", "2025-12-31", "ルル"),
    ("ima", "いま、そしてこれから", "自作曲「ビバリウム」と日産スタジアム", "2026-01-01", "9999", "ビバリウム"),
]
CAT_PAGES = [("release", "リリース"), ("live", "ライブ・ツアー"), ("tieup", "タイアップ・テレビ")]

esc = html.escape
MV = json.load(open(os.path.join(ROOT, "data", "mv.json"), encoding="utf-8"))
# 公式のライブ映像（【LIVE映像】）。date はその公演の年表の日付で、年表のその日の項目に動画をのせる
LIVE_BY_DATE = {}
for _v in json.load(open(os.path.join(ROOT, "data", "live_videos.json"), encoding="utf-8")):
    _k = f"live:{_v['song']}（{_v['where']}）"
    MV[_k] = {"id": _v["id"], "title": f"【LIVE映像】{_v['song']} {_v['where']}", "kind": "ライブ映像", "live_date": _v["date"]}
    if _v["date"]:
        LIVE_BY_DATE.setdefault(_v["date"], []).append(_k)
SETLISTS = json.load(open(os.path.join(ROOT, "data", "setlists.json"), encoding="utf-8"))  # setlist.fm から（ファン投稿）
SL_ID = {x["sfid"]: x for x in SETLISTS}
OFFICIAL = json.load(open(os.path.join(ROOT, "data", "official_setlists.json"), encoding="utf-8"))  # Ado Staff 公式 X の告知（優先）
OFF_DATE = {d: o for o in OFFICIAL for d in o["dates"]}
SL_DATE = {}
for x in SETLISTS:
    SL_DATE.setdefault(x["date"], []).append(x)
CREDITS = json.load(open(os.path.join(ROOT, "data", "credits.json"), encoding="utf-8"))  # MV の説明欄から: イラスト・映像の作り手と X
# 再生回数。~/knowledge-os/raw/ado_x/ado_x.py が毎朝書き出す {"date", "yt": {動画ID: 回数}, "nico": {sm番号: 回数}}
_vp = os.path.join(ROOT, "data", "views.json")
VIEWS = json.load(open(_vp, encoding="utf-8")) if os.path.exists(_vp) else {"date": "", "yt": {}, "nico": {}}
MAGS = sorted(json.load(open(os.path.join(ROOT, "data", "magazines.json"), encoding="utf-8")), key=lambda e: e["date"])
_g = json.load(open(os.path.join(ROOT, "data", "goods.json"), encoding="utf-8"))  # 公式発表から: グッズ（商品名・当時の税込価格・販売期間）
GOODS, GOODS_CHECKED = sorted(_g["goods"], key=lambda e: e["periods"][0]["s"], reverse=True), _g["checked"]
T = sorted(json.load(open(os.path.join(ROOT, "data", "timeline.json"), encoding="utf-8")),
           key=lambda e: e["date"])


def expand_shows(T):
    """ツアー・複数日公演の "shows" を 1 公演 = 1 項目に展開する（どれだけ行動したかを日ごとに見せるため）。"""
    out = []
    for e in T:
        shows = e.get("shows")
        if not shows:
            out.append(e)
            continue
        m = re.search(r"「([^」]+)」", e["title"])
        name = m.group(1) if m else e["title"]
        n = len(shows)
        for i, x in enumerate(shows, 1):
            tag = "初日" if i == 1 else ("千秋楽" if i == n else "")
            info = f"{x['venue']}。全 {n} 公演の {i} 公演目" + (f"（{tag}）" if tag and n > 1 else "") + "。"
            if i == 1:
                e2 = dict(e)
                e2["note"] = (e.get("note", "") + " " if e.get("note") else "") + f"{x['place']}・{info}"
                e2.pop("shows", None)
                out.append(e2)
            else:
                out.append({"date": x["date"], "cat": "live", "title": f"「{name}」{x['place']} 公演", "note": info, "big": False, "show": True})
    return sorted(out, key=lambda e: e["date"])


T = expand_shows(T)


def year_stats(y):
    ev = [e for e in T if e["date"][:4] == y]
    c = lambda cats: sum(1 for e in ev if e["cat"] in cats)
    parts = [("ライブ", c({"live"}), "公演"), ("リリース", c({"release", "tieup"}), "件"), ("歌ってみた", c({"cover"}), "曲"),
             ("客演", c({"feat"}), "曲"), ("テレビ・ラジオ", c({"media"}), "件")]
    return " ／ ".join(f"{a} {n} {u}" for a, n, u in parts if n)


def fmt(d):
    p = d.split("-")
    s = p[0] + "年"
    if len(p) > 1:
        s += str(int(p[1])) + "月"
    if len(p) > 2:
        s += str(int(p[2])) + "日"
    return s


def era_of(d):
    for e in ERAS:
        if e[3] <= d <= e[4] + "~":
            return e
    return ERAS[-1]


def thumb_url(vid, size="hqdefault"):
    return f"https://i.ytimg.com/vi/{vid}/{size}.jpg"


def watch(vid):
    return f"https://www.youtube.com/watch?v={vid}"


def nico_url(sm):
    return f"https://www.nicovideo.jp/watch/{sm}"


def link_of(m):
    """動画の飛び先と、サムネイル URL と、サービス名。YouTube を優先し、無ければニコニコ動画。"""
    if m.get("id"):
        return watch(m["id"]), thumb_url(m["id"]), "YouTube"
    return nico_url(m["nico"]), m["nico_thumb"], "ニコニコ動画"


def thumb(song, cls="pic"):
    m = MV.get(song)
    if not m:
        return f'<div class="{cls} ph"></div>'
    _, src, svc = link_of(m)
    return f'<img class="{cls}" src="{src}" alt="{esc(m["title"])} のサムネイル（{svc}）" loading="lazy">'


def songs_in(e):
    """年表の項目の「」から、MV がある曲名を拾う。"""
    out = []
    for q in re.findall(r"「([^」]+)」", e["title"] + " " + e.get("note", "")):
        for k in MV:
            if (k == q or (len(k) >= 2 and k in q)) and k not in out:
                out.append(k)
    return out


def where(m, svc):
    if m.get("by"):
        return f"{svc} で見る（{esc(m['by'])} 公式）"
    return f"{svc} で見る（Ado 公式チャンネル）" if svc == "YouTube" else "ニコニコ動画で見る（Ado さんの投稿）"


def man(n):
    """4億3525万回 / 709万回 / 9.2万回 の形（1 万未満はそのまま）"""
    if n < 10_000:
        return f"{n:,}回"
    if n < 1_000_000:
        return f"{n // 1000 / 10:g}万回"
    o, m = divmod(n // 10_000, 10_000)
    return (f"{o}億" if o else "") + (f"{m}万" if m or not o else "") + "回"


def vc(m, svc):
    """その動画の再生回数（取れていなければ 0）"""
    return VIEWS["yt"].get(m.get("id"), 0) if svc == "yt" else VIEWS["nico"].get(m.get("nico"), 0)


def vline(m):
    a = [f'<span style="white-space:nowrap">{n} {man(vc(m, k))}</span>' for k, n in (("yt", "YouTube"), ("nico", "ニコニコ")) if vc(m, k)]
    return f'<span class="vc">▶ {" ／ ".join(a)}</span>' if a else ""


def credit_line(k):
    """MV の作り手（イラスト・映像）を、X のアカウントへのリンクつきで 1 行に。"""
    rows = CREDITS.get(k)
    if not rows:
        return ""
    parts = []
    for r in rows:
        name = esc(r["name"])
        if r.get("x"):
            name = f'<a href="https://x.com/{esc(r["x"])}" target="_blank" rel="noopener">{name}<small>@{esc(r["x"])}</small></a>'
        parts.append(f'<span class="cr"><b>{esc(r["role"])}</b> {name}</span>')
    return '<p class="crl">🎨 ' + " ／ ".join(parts) + "</p>"


def mv_card(k):
    m = MV[k]
    href, src, svc = link_of(m)
    if svc == "YouTube":
        src = thumb_url(m["id"], "mqdefault")
    nico = ""
    if m.get("id") and m.get("nico"):
        nico = f'<a class="nl" href="{nico_url(m["nico"])}" target="_blank" rel="noopener">ニコニコ動画でも見る →</a>'
    return (f'<div class="mvw"><a class="mv{" nc" if svc != "YouTube" else ""}" href="{href}" target="_blank" rel="noopener">'
            f'<span class="th"><img src="{src}" alt="" loading="lazy"><i>▶</i></span>'
            f'<span class="mt">{esc(m["title"])}<small>{where(m, svc)}</small>{vline(m)}</span></a>{nico}{credit_line(k)}</div>')


def x_embed(url):
    return (f'<div class="xpost"><blockquote class="twitter-tweet" data-lang="ja" data-dnt="true">'
            f'<a href="{url}">公式 X のポストを見る</a></blockquote></div>')


def setlist_body(songs):
    body, n, cur, start = "", 0, [], 1
    for x in songs:
        if x.get("sec"):
            if cur:
                body += f'<ol start="{start}">' + "".join(cur) + "</ol>"
            start, cur = n + 1, []
            body += f'<p class="sec">{esc(x["sec"])}</p>'
        else:
            n += 1
            small = f'<small>{esc(x["n"])}</small>' if x.get("n") else ""
            cur.append(f'<li>{esc(x["t"])}{small}</li>')
    if cur:
        body += f'<ol start="{start}">' + "".join(cur) + "</ol>"
    return f'<div class="slb">{body}</div>', n


def tieup_cards(t):
    """タイアップ先（映画・アニメ・CM など）の公式動画。ファイルは置かず、YouTube のサムネイルを直接表示して動画にリンクする。"""
    cards = "".join(
        f'<a class="mv tu" href="{watch(v["id"])}" target="_blank" rel="noopener">'
        f'<span class="th"><img src="{thumb_url(v["id"], "mqdefault")}" alt="" loading="lazy"><i>▶</i></span>'
        f'<span class="mt">{esc(v["kind"])}<small>{esc(v["by"])}（YouTube 公式）</small></span></a>' for v in t["videos"])
    return f'<div class="tuw"><p class="tul">🎬 タイアップ先の動画 — {esc(t["work"])}</p>{cards}</div>'


def item(e, show_year=True):
    name, color = CATS.get(e["cat"], ("その他", "#64748b"))
    note = f'<p>{esc(e["note"])}</p>' if e.get("note") else ""
    note += "".join(mv_card(k) for k in (e.get("videos") or songs_in(e)) if k in MV)
    if e.get("tieup"):
        note += tieup_cards(e["tieup"])
    if e["cat"] == "live":
        note += "".join(mv_card(k) for k in LIVE_BY_DATE.get(e["date"], []) if k not in (e.get("videos") or []))
    sl = SL_ID.get(e.get("sfid")) or (SL_DATE[e["date"]][0] if e["cat"] == "live" and len(SL_DATE.get(e["date"], [])) == 1 else None)
    off = OFF_DATE.get(e["date"]) if e["cat"] == "live" else None
    if off:
        src = f'出典: <a href="{esc(off["x"])}" target="_blank" rel="noopener">Ado Staff 公式 X</a>'
        if off.get("playlist"):
            src += f'・<a href="{esc(off["playlist"])}" target="_blank" rel="noopener">公式プレイリスト</a>'
        if len(off["dates"]) > 1:
            src += "（ツアー共通のセットリスト）"
        if off.get("note"):
            src += "。" + esc(off["note"])
        body, n = setlist_body(off["songs"])
        note += f'<details class="sl"><summary>セットリスト（公式・{n} 曲）</summary>{body}<p class="src">{src}</p></details>'
    if sl and sl.get("songs"):
        body, n = setlist_body(sl["songs"])
        lab = f"この日のファンの記録（setlist.fm・{n} 曲）" if off else f"セットリスト（{n} 曲）"
        note += (f'<details class="sl{" fan" if off else ""}"><summary>{lab}</summary>{body}'
                 f'<p class="src">出典: <a href="{esc(sl["url"])}" target="_blank" rel="noopener">setlist.fm</a>（ファンによる投稿をもとに曲名を日本語にしています。公式発表と違う場合があります）</p></details>')
    if e.get("x"):
        note += x_embed(e["x"])
    star = ' big' if e.get("big") else ''
    return (f'<li class="ev{star}"><div class="dt">{fmt(e["date"]) if show_year else fmt(e["date"])[5:] or fmt(e["date"])}</div>'
            f'<div class="bd"><span class="chip" style="--c:{color}">{name}</span>'
            f'<h3>{esc(e["title"])}</h3>{note}</div></li>')


def timeline(events, by_year=True):
    if not events:
        return '<p class="empty">まだ記録がありません。</p>'
    out, cur = [], None
    for e in events:
        y = e["date"][:4]
        if by_year and y != cur:
            if cur:
                out.append("</ol>")
            st = year_stats(y)
            out.append(f'<h2 class="yr" id="y{y}"><a href="{{R}}year/{y}.html">{y}年</a> <small class="ys">{len([x for x in T if x["date"][:4] == y])} のできごと{"（" + st + "）" if st else ""}</small></h2><ol class="tl">')
            cur = y
        out.append(item(e))
    out.append("</ol>")
    if not by_year:
        out.insert(0, '<ol class="tl">')
    return "\n".join(out)


YEARS = sorted({e["date"][:4] for e in T})

NAV = [("index.html", "基地トップ"), ("timeline.html", "全部の年表"), ("era/hajimari.html", "ニコニコ時代"), ("covers.html", "歌ってみた"), ("views.html", "再生回数"), ("magazines.html", "雑誌インタビュー"), ("goods.html", "グッズ一覧"),
       ("release.html", "リリース"), ("live.html", "ライブ"), ("tieup.html", "タイアップ"), ("mv.html", "MV"), ("x.html", "公式Xまとめ"),
       ("schedule.html", "これからの予定"), ("about.html", "この基地について")]

CSS = """
:root{--bg:#f4f6fb;--card:#fff;--ink:#1e2433;--sub:#5b6478;--line:#e3e7f0;--ac:#2f5bea;--ac2:#e0457b;--yl:#ffd84d;--hd:#14193a}
@media (prefers-color-scheme:dark){:root{--bg:#0e1222;--card:#171c31;--ink:#e8ebf5;--sub:#a3abc2;--line:#2a3150;--ac:#7c9bff;--ac2:#ff7aa5;--hd:#0a0d1c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:"Hiragino Sans","Noto Sans JP",sans-serif;line-height:1.8;font-size:16px}
a{color:var(--ac)}img{max-width:100%;display:block}
.top{background:var(--hd);color:#fff}.top .in{max-width:1180px;margin:auto;padding:12px 16px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.logo{color:#fff;text-decoration:none;font-weight:800;font-size:20px;letter-spacing:.02em}.logo span{color:var(--yl)}
.badge{font-size:11px;border:1px solid #fff6;border-radius:99px;padding:1px 8px;color:#fffc}
.gnav{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.gnav ul{max-width:1180px;margin:auto;padding:0 8px;list-style:none;display:flex;overflow-x:auto;gap:2px}
.gnav a{display:block;padding:10px 12px;white-space:nowrap;text-decoration:none;color:var(--ink);font-size:14px;font-weight:600;border-bottom:3px solid transparent}
.gnav a.on,.gnav a:hover{border-color:var(--ac2);color:var(--ac2)}
.hero{max-width:1180px;margin:16px auto 0;padding:0 16px}.hero img,.hero .ph{width:100%;aspect-ratio:2.5/1;object-fit:cover;border-radius:14px}
.ph{background:linear-gradient(135deg,#2f5bea,#8b5cf6 55%,#e0457b)}
.layout{max-width:1180px;margin:20px auto;padding:0 16px;display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:24px}
@media(max-width:900px){.layout{grid-template-columns:1fr}}
main>section,.box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;margin-bottom:20px}
.crumb{font-size:13px;color:var(--sub);margin-bottom:8px}.crumb a{color:var(--sub)}
h1{font-size:26px;line-height:1.4;margin:0 0 8px}h2{font-size:20px;margin:0 0 12px}
.lead{color:var(--sub);margin:0}
.sec-t{display:flex;align-items:center;gap:8px}.sec-t:before{content:"";width:6px;height:22px;background:var(--ac2);border-radius:3px}
.eras{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}
.era{display:block;text-decoration:none;color:inherit;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--bg);transition:transform .15s}
.era:hover{transform:translateY(-3px)}.pic{border-radius:10px;}.era .pic{border-radius:0;width:100%;aspect-ratio:16/10;object-fit:cover}
.era div.t{padding:10px 12px}.era b{display:block;font-size:16px}.era small{color:var(--sub);font-size:12.5px;line-height:1.5;display:block}
.era .n{font-size:12px;color:var(--ac2);font-weight:700}
.years{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:8px}
.years a{display:block;text-align:center;padding:10px 4px;border-radius:10px;background:var(--bg);border:1px solid var(--line);text-decoration:none;color:var(--ink);font-weight:700}
.years a small{display:block;font-weight:400;color:var(--sub);font-size:12px}
.years a:hover{border-color:var(--ac)}
.yr{margin:24px 0 8px;font-size:22px}.yr a{color:var(--ink);text-decoration:none}.yr:first-child{margin-top:0}
.tl{list-style:none;margin:0;padding:0;border-left:3px solid var(--line);margin-left:6px}
.ev{position:relative;padding:4px 0 14px 18px;display:grid;grid-template-columns:120px 1fr;gap:10px}
.ev:before{content:"";position:absolute;box-sizing:border-box;left:-10px;top:10px;width:17px;height:17px;border-radius:50%;background:var(--card);border:3px solid var(--line)}
.ev.big:before{background:var(--yl);border-color:var(--ac2)}
.ev .dt{font-size:13.5px;color:var(--sub);font-weight:700;padding-top:2px}
.ev h3{margin:2px 0 0;font-size:16.5px;line-height:1.5}.ev.big h3{color:var(--ac2)}.ev p{margin:2px 0 0;font-size:14.5px;color:var(--sub)}
@media(max-width:560px){.ev{grid-template-columns:1fr;gap:0}}
.chip{display:inline-block;font-size:11.5px;font-weight:700;color:var(--c);border:1px solid var(--c);border-radius:99px;padding:0 8px;line-height:1.7}
.up{list-style:none;margin:0;padding:0}.up li{display:flex;gap:12px;padding:10px 0;border-bottom:1px dashed var(--line)}
.up li:last-child{border:0}.up .d{flex:0 0 74px;text-align:center;background:var(--bg);border-radius:10px;padding:4px;font-weight:800;line-height:1.3}
.up .d small{display:block;font-weight:400;font-size:11px;color:var(--sub)}.up .k{font-size:11.5px;color:var(--ac2);font-weight:700}
.side .box{padding:16px}.side h2{font-size:16px}.side ul{list-style:none;margin:0;padding:0}.side li a{display:block;padding:6px 4px;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink);font-size:14.5px}
.side li a:hover{color:var(--ac2)}.side .note{font-size:13px;color:var(--sub);margin:0}
.side .sticky{position:sticky;top:56px}
.notice{font-size:13.5px;background:var(--bg);border-left:4px solid var(--yl);padding:10px 12px;border-radius:6px;color:var(--sub)}
.pager{display:flex;justify-content:space-between;gap:10px;margin-top:10px;flex-wrap:wrap}
.pager a{padding:8px 14px;border:1px solid var(--line);border-radius:99px;text-decoration:none;background:var(--card)}
.empty{color:var(--sub)}
.sl{margin-top:8px}.sl summary{display:inline-block;cursor:pointer;list-style:none;font-size:13px;font-weight:700;padding:3px 14px;border-radius:99px;background:#000;color:#ffd84d;border:1px solid #ffd84d}
.sl summary::-webkit-details-marker{display:none}.sl.fan summary{color:#c9c9c9;border-color:#777;font-weight:600}.sl summary:hover{background:#1a1a1a}.sl[open] summary{margin-bottom:6px}
.sl .slb{padding:8px 12px;background:var(--bg);border:1px solid var(--line);border-radius:10px;max-width:520px}
.sl ol{margin:0;padding-left:24px;font-size:14px;line-height:1.75}.sl .sec{margin:6px 0 2px;font-weight:700;color:var(--ac2);font-size:13px}
.sl ol li small{color:var(--sub);font-size:12px;margin-left:6px}.sl .src{font-size:12px;color:var(--sub);margin:4px 0 0}
.ys{font-size:13px;color:var(--sub);font-weight:400}.ys2{margin:4px 0 0;font-size:14px;color:var(--ac2);font-weight:700}
.bars{display:grid;gap:9px}.br{display:grid;grid-template-columns:44px 1fr 110px;gap:8px;align-items:center;text-decoration:none;color:var(--ink);font-size:13.5px}
.bt{position:relative;height:28px;overflow:visible}
.bt i{position:absolute;left:0;height:17px;width:0;border-radius:9px;transition:width 1.3s cubic-bezier(.2,.8,.2,1) var(--d,0s);overflow:hidden}
.bars.on .bt i{width:var(--w)}
.b1{top:0;z-index:1;background:linear-gradient(180deg,#e4f7ff 0%,#9fe0ff 38%,#5fc6f3 72%,#a6e4ff 100%);
box-shadow:inset 0 1px 0 rgba(255,255,255,.85),inset 0 -4px 6px rgba(20,90,150,.35),0 3px 0 #2f8fc0,0 5px 0 #1d6a93,0 9px 14px rgba(0,0,0,.45)}
.b2{top:8px;left:6px;z-index:2;background:linear-gradient(180deg,#5d7ad8 0%,#2a47a3 38%,#15297a 72%,#3353b8 100%);
box-shadow:inset 0 1px 0 rgba(190,210,255,.6),inset 0 -4px 6px rgba(0,8,40,.55),0 3px 0 #0d1d5e,0 5px 0 #081241,0 9px 14px rgba(0,0,0,.5)}
.bt i::before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(255,255,255,.6) 0%,rgba(255,255,255,.1) 45%,transparent 55%);mix-blend-mode:screen}
@media (prefers-reduced-motion:reduce){.bt i{transition:none}}.bn small{color:var(--sub);font-size:12px}
.br:hover .by{color:var(--ac2)}
main>section.glass{position:relative;border:1px solid rgba(140,180,255,.3);border-radius:18px;
background:linear-gradient(180deg,rgba(255,255,255,.07),rgba(255,255,255,.015) 40%),linear-gradient(135deg,rgba(40,70,160,.35),rgba(10,20,60,.55));
backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
box-shadow:-1px 1px 0 rgba(40,110,150,.8),-2px 2px 0 rgba(22,70,110,.8),-3px 3px 0 rgba(12,45,80,.8),-4px 4px 0 rgba(6,25,50,.75),-5px 5px 0 rgba(4,18,40,.7),-18px 28px 40px rgba(0,0,0,.55),14px 10px 26px rgba(0,0,0,.4);
transform:translateY(-2px);margin:0 6px 24px 4px}
main>section.glass::before{content:"";position:absolute;left:-1px;top:-1px;width:22px;height:22px;border-top:2px solid #ffd84d;border-left:2px solid #ffd84d;border-top-left-radius:16px;opacity:.9;pointer-events:none}
main>section.glass::after{content:"";position:absolute;right:12px;top:12px;width:6px;height:6px;border-radius:50%;background:rgba(77,141,255,.75);box-shadow:0 0 8px rgba(77,141,255,.75),0 0 2px #fff inset;animation:breathe 3.2s ease-in-out infinite}
@keyframes breathe{0%,100%{opacity:.55}50%{opacity:1}}
@media(max-width:900px){main>section.glass{margin:0 0 20px}}
@media(prefers-reduced-motion:reduce){main>section.glass::after{animation:none}}
.shows{margin-top:8px;border:1px solid var(--line);border-radius:10px;background:var(--bg);max-width:560px}
.shows summary{cursor:pointer;padding:6px 12px;font-size:14px;font-weight:700;color:var(--ac)}
.shows table{width:100%;border-collapse:collapse;font-size:13.5px}.shows th,.shows td{padding:5px 10px;border-top:1px solid var(--line);text-align:left;vertical-align:top}
.shows th{font-size:12px;color:var(--sub);font-weight:700}.shows td:first-child{white-space:nowrap;color:var(--sub)}
.mv{display:flex;gap:10px;align-items:center;margin-top:8px;padding:6px;border:1px solid var(--line);border-radius:10px;text-decoration:none;color:var(--ink);background:var(--bg);max-width:460px}
.mv:hover{border-color:#ff4d6a}.mv.nc:hover{border-color:#bbb}.mv.nc .th i{color:#e6e6e6;border-color:#e6e6e6}
.mvw .nl{display:inline-block;font-size:12.5px;margin:4px 0 0 4px}
.crl{margin:4px 0 0 4px;font-size:12.5px;color:var(--sub);line-height:1.7;max-width:460px}.crl .cr b{font-weight:700;color:var(--ac2);margin-right:2px}
.crl a{color:var(--ink);text-decoration:none;border-bottom:1px dotted var(--sub)}.crl a small{color:var(--sub);font-size:11px;margin-left:3px}.crl a:hover{color:var(--ac)}
.tuw{margin-top:10px;padding:8px 10px 4px;border-left:3px solid #ffd84d;background:color-mix(in srgb,#ffd84d 6%,transparent);border-radius:0 10px 10px 0;max-width:480px}
.tul{margin:0 0 4px;font-size:13px;font-weight:700;color:#ffd84d}.tuw .mv{margin:6px 0}.tuw .mv:hover{border-color:#ffd84d}.tuw .mv .th i{color:#ffd84d;border-color:#ffd84d}.mv .th{position:relative;flex:0 0 160px}.mv .th img{width:160px;aspect-ratio:16/9;object-fit:cover;border-radius:6px}
.mv .th i{position:absolute;inset:0;margin:auto;width:34px;height:24px;border-radius:7px;background:#000c;color:#ff4d6a;border:1px solid #ff4d6a;font-style:normal;font-size:12px;display:grid;place-items:center}
.mv .mt{font-size:14px;font-weight:700;line-height:1.5}.mv .mt small{display:block;font-weight:400;color:var(--sub);font-size:12px}
@media(max-width:560px){.mv .th{flex-basis:120px}.mv .th img{width:120px}}
.xpost{max-width:460px;margin-top:6px}.xpost .twitter-tweet{margin:6px 0!important}
.hero .htxt{background:var(--hd);color:#fff;border-radius:14px;padding:26px 24px;margin-bottom:10px}.hero .htxt b{display:block;font-size:clamp(26px,5vw,42px);line-height:1.25;letter-spacing:.02em}.hero .htxt p{margin:10px 0 0;font-size:15px;line-height:1.8;opacity:.92}.hero .htxt .xs{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:14px;padding-top:12px;border-top:1px solid rgba(255,255,255,.25);font-size:14px}.hero .htxt .xs a{color:#fff}
.mosaic{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;border-radius:14px;overflow:hidden}
.mosaic a{position:relative;display:block}.mosaic img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;transition:opacity .15s}.mosaic a:hover img{opacity:.8}
@media(max-width:700px){.mosaic{grid-template-columns:repeat(2,1fr)}}
.mvgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}
.mvgrid a{text-decoration:none;color:var(--ink);font-size:14px;font-weight:700;line-height:1.5}.mvgrid img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:10px;margin-bottom:4px}
.xgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;align-items:start}
.xgrid h3{font-size:15px;margin:0}.credit{font-size:12.5px;color:var(--sub);margin:6px 0 0}
.mg{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;align-items:start}
.mg .c{border:1px solid var(--line);border-radius:12px;background:var(--bg);padding:14px}
.mg .c .mz{font-size:18px;font-weight:800;line-height:1.35}.mg .c .is{font-size:14px;color:var(--sub);font-weight:700}
.mg .c .dt2{font-size:12.5px;color:var(--sub);margin-top:2px}.mg .c p{font-size:14px;margin:8px 0 0}
.mg .c .k{display:inline-block;font-size:11.5px;font-weight:700;border-radius:99px;padding:0 8px;border:1px solid var(--c);color:var(--c);margin-bottom:6px}
.xbtn{display:inline-block;margin-top:10px;font:inherit;font-size:12.5px;font-weight:700;padding:3px 12px;border-radius:99px;background:#000;color:#e6e6e6;border:1px solid #e6e6e6;cursor:pointer;margin-right:6px}
.xbtn:hover{background:#1a1a1a}.mg .xwrap .xpost{max-width:100%}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}.stats div{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 14px;text-align:center;font-size:12.5px;color:var(--sub)}
.stats b{display:block;font-size:22px;color:var(--ac2)}
.flt{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 0}.flt button{font:inherit;font-size:13.5px;padding:5px 14px;border-radius:99px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer}
.flt button.on{background:var(--ac2);border-color:var(--ac2);color:#fff}
.cv{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.cv .c{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--bg)}
.cv .c img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}
.cv .c .b{padding:8px 10px 10px}.cv .c b{display:block;font-size:15px;line-height:1.45}.cv .c .d{font-size:12px;color:var(--sub)}
.cv .c .ln{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.cv .c .ln a{font-size:12px;font-weight:700;text-decoration:none;padding:2px 9px;border-radius:99px;color:#fff}
.cv .c .ln a{background:#000;color:var(--bc);border:1px solid var(--bc)}.cv .c .ln a:hover{background:#1a1a1a}
.cv .c .ln a.y{--bc:#ff4d6a}.cv .c .ln a.n{--bc:#e6e6e6}
.cv .c .tag{display:inline-block;font-size:11px;color:var(--ac2);border:1px solid var(--ac2);border-radius:99px;padding:0 7px;margin-left:4px}
.vc{display:block;font-size:12px;font-weight:400;color:var(--sub);font-variant-numeric:tabular-nums;line-height:1.6}
.vr{list-style:none;margin:0;padding:0}.vr li{display:grid;grid-template-columns:2em 112px minmax(0,1fr) auto;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.vr .no{font-weight:800;color:var(--sub);text-align:right}.vr img{width:112px;aspect-ratio:16/9;object-fit:cover;border-radius:6px}
.vr b{display:block;line-height:1.45}.vr .tag{font-size:11px;color:var(--sub);border:1px solid var(--line);border-radius:99px;padding:0 7px;white-space:nowrap}
.vr .nums{display:grid;gap:4px;text-align:right;font-variant-numeric:tabular-nums}.vr .nums a{font-size:14px;font-weight:700;text-decoration:none;color:var(--ink);white-space:nowrap}.vr .nums a small{font-weight:400;color:var(--sub);margin-right:6px}.vr .nums a:hover{text-decoration:underline}
.gd .c .st{float:right;font-size:11.5px;font-weight:700;border-radius:99px;padding:1px 9px;border:1px solid var(--line);color:var(--sub)}
.gd .c .st.now{background:var(--ac2);border-color:var(--ac2);color:#fff}.gd .c .st.next{border-color:var(--ac);color:var(--ac)}
.gd .per{list-style:none;margin:6px 0 0;padding:0;font-size:12.5px;color:var(--sub)}.gd .per li{margin:1px 0}
.gd details{margin-top:10px}.gd summary{cursor:pointer;font-size:14px;font-weight:700;color:var(--ac)}
.gd .it{list-style:none;margin:8px 0 0;padding:0;font-size:13.5px}.gd .it li{display:flex;gap:10px;justify-content:space-between;padding:5px 0;border-top:1px solid var(--line)}
.gd .it b{font-weight:700;white-space:nowrap}.gd .it i{font-style:normal;font-size:11px;color:var(--ac2);margin-left:6px;white-space:nowrap}.gd .it li.hit{background:color-mix(in srgb,var(--yl) 28%,transparent)}
.gd .src{font-size:12.5px;margin:10px 0 0!important}.gd .src a{display:inline-block;margin-right:12px}
.gq{font:inherit;width:100%;box-sizing:border-box;margin-top:12px;padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink)}
.nx{margin:0;padding-left:1.2em}.flt+.flt{margin-top:8px}
@media(max-width:600px){.vr li{grid-template-columns:1.6em 80px minmax(0,1fr);gap:8px}.vr img{width:80px}.vr .nums{grid-column:3;text-align:left}}
footer{background:var(--hd);color:#c8cde0;font-size:13px;text-align:center;padding:28px 16px;line-height:1.85}footer a{color:#fff}
footer .fi{max-width:620px;margin:auto}footer p{margin:0 0 14px}footer .f1{font-weight:700;color:#fff;font-size:14px;margin-bottom:10px}footer .fl{margin:0;font-size:12.5px}
"""


def sidebar():
    eras = "".join(f'<li><a href="{{R}}era/{e[0]}.html">{e[1]}</a></li>' for e in ERAS)
    years = "".join(f'<li><a href="{{R}}year/{y}.html">{y}年</a></li>' for y in YEARS)
    return f"""<aside class="side">
<div class="box"><h2>🔑 この基地について</h2><p class="note">Ado さんの歩みを、ニコニコ動画のころから今まで、あなたと一緒にたどれる<b>非公式</b>の年表サイトです。毎月のイベントごとに書き足していきます。公式とは関係ありません。</p></div>
<div class="box"><h2>🎤 歌ってみた</h2><p class="note">Ado さんの歌声の原点を、投稿順にたどれます。</p><ul><li><a href="{{R}}covers.html">歌ってみた まとめ（{sum(1 for e in T if e["cat"] == "cover") + 1} 曲）</a></li></ul></div>
<div class="box"><h2>▶ 再生回数</h2><p class="note">みんなで聴いてきた回数を、歌ってみたも一緒に毎朝記録しています。</p><ul><li><a href="{{R}}views.html">再生回数の記録</a></li></ul></div>
<div class="box"><h2>📚 雑誌インタビュー</h2><p class="note">Ado さんの言葉に、誌面でも触れられます。公式 X で告知された表紙・インタビュー・対談をまとめました。</p><ul><li><a href="{{R}}magazines.html">雑誌インタビュー まとめ（{len(MAGS)} 件）</a></li></ul></div>
<div class="box"><h2>🎁 グッズ一覧</h2><p class="note">初ライブから今のツアーまで、公式グッズの名前と価格を振り返れます。</p><ul><li><a href="{{R}}goods.html">過去・現在のグッズ一覧（{len(GOODS)} 企画）</a></li></ul></div>
<div class="box"><h2>🗺 時代でたどる</h2><ul>{eras}</ul></div>
<div class="box sticky"><h2>📅 年でたどる</h2><ul>{years}</ul>
<h2 style="margin-top:14px">📣 公式はこちら</h2><ul>
<li><a href="https://www.universal-music.co.jp/ado/" rel="noopener" target="_blank">公式サイト（ユニバーサル ミュージック）</a></li>
<li><a href="https://www.youtube.com/@Ado1024" rel="noopener" target="_blank">公式 YouTube チャンネル</a></li>
<li><a href="https://x.com/ado1024imokenp" rel="noopener" target="_blank">Ado さんの X（@ado1024imokenp）</a></li>
<li><a href="https://x.com/ado_staff" rel="noopener" target="_blank">Ado Staff の X（@ado_staff）</a></li>
<li><a href="https://cloud9pro.co.jp/artist/profile/ado/" rel="noopener" target="_blank">クラウドナイン プロフィール</a></li></ul></div>
</aside>"""


def page(path, title, desc, body, crumb=None, hero=False):
    depth = path.count("/")
    R = "../" * depth
    nav = "".join(f'<li><a href="{R}{h}"{" class=on" if h == path else ""}>{t}</a></li>' for h, t in NAV)
    cr = ""
    if crumb:
        cr = '<div class="crumb"><a href="' + R + 'index.html">基地トップ</a> › ' + " › ".join(crumb) + "</div>"
    full = NAME if path == "index.html" else f"{title}｜{NAME}"
    heroh = f'<div class="hero">{hero}</div>' if hero else ""
    og = thumb_url(MV["うっせぇわ"]["id"], "hqdefault")  # 公式 MV のサムネイル（YouTube）。AI 画像は置かない
    widgets = '<script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>' if "twitter-tweet" in body else ""
    doc = f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:title" content="{esc(full)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{SITE}{path}">
{f'<meta property="og:image" content="{og}"><meta name="twitter:card" content="summary_large_image">' if og else ''}
<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag('js',new Date());gtag('config','{GA}');</script>
<style>{CSS}</style></head><body>
<header class="top"><div class="in"><a class="logo" href="{R}index.html">Ado 非公式<span>ワクワク</span>秘密基地</a><span class="badge">非公式ファンサイト</span></div></header>
<nav class="gnav"><ul>{nav}</ul></nav>
{heroh}
<div class="layout"><main>{cr}{body}</main>{sidebar()}</div>
<footer><div class="fi">
<p class="f1">{NAME}</p>
<p>Ado さんを応援する<b>非公式</b>のファンサイトです。<br>Ado さん本人・所属事務所・レーベルとは関係ありません。</p>
<p>掲載情報は、公開されている報道・公式発表をもとにしています。<br>最新・正確な情報は<a href="https://www.universal-music.co.jp/ado/" target="_blank" rel="noopener">公式サイト</a>でご確認ください。</p>
<p>公式の画像ファイルの複製・転載はしていません。<br>MV のサムネイルは YouTube・ニコニコ動画から、<br>公式 X の画像は X の埋め込みで表示しています。<br>（権利は各権利者に帰属します）</p>
<p class="fl"><a href="{R}about.html">この基地について・プライバシー</a><br>最終更新: {TODAY}</p>
</div></footer>
{widgets}</body></html>"""
    doc = doc.replace("{R}", R)
    p = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(doc)
    PAGES.append(path)


def upcoming_box(limit, title="これからの予定", more=True):
    link = '<p style="margin:10px 0 0;text-align:right"><a href="{R}schedule.html">予定をもっと見る →</a></p>' if more else ""
    return f"""<section><h2 class="sec-t">{title}</h2>
<ul class="up" id="up" data-limit="{limit}"><li class="empty">読み込み中…</li></ul>{link}
<p class="notice" style="margin-top:12px">予定は公式発表・報道をもとに毎週まとめています。変更になることがあるので、お出かけ前に公式の最新情報もあわせてご確認ください。</p></section>
<script src="{{R}}upcoming.js"></script><script>
(function(){{var el=document.getElementById('up'),lim=+el.dataset.limit,t=new Date(),pad=function(n){{return('0'+n).slice(-2)}},
today=t.getFullYear()+'-'+pad(t.getMonth()+1)+'-'+pad(t.getDate()),K={{live:'ライブ',release:'リリース',tieup:'タイアップ',event:'イベント',anniv:'記念日',media:'テレビ・ラジオ・配信',ticket:'チケット'}},
W='日月火水木金土',it=(window.ADO_UPCOMING||[]).filter(function(e){{return e.date>=today}}).slice(0,lim);
if(!it.length){{el.innerHTML='<li class="empty">いま分かっている予定はありません。</li>';return}}
el.innerHTML=it.map(function(e){{var d=new Date(e.date+'T00:00:00');return '<li><div class="d">'+(e.when?e.when[0]+'<small>'+e.when[1]+'</small>':(d.getMonth()+1)+'/'+d.getDate()+'<small>'+d.getFullYear()+'（'+W[d.getDay()]+'）</small>')+'</div><div><span class="k">'+(K[e.kind]||'')+'</span><div>'+e.title.replace(/[<>&]/g,'')+'</div></div></li>'}}).join('')}})();
</script>"""


def vague(e):
    """タイトルに「要確認」がある予定は、日付をぼかして when に「11月」「上旬（予定）」を入れ、タイトルから注記を外す。"""
    t = e["title"]
    if "要確認" not in t:
        return e
    m = int(e["date"][5:7])
    pm = re.search(r"(\d+)\s*月\s*(上旬|中旬|下旬)予定", t)
    part = pm.group(2) if pm else ("" if e["date"].endswith("-01") else ("上旬" if int(e["date"][8:]) <= 10 else "中旬" if int(e["date"][8:]) <= 20 else "下旬"))
    if pm:
        m = int(pm.group(1))
    t = re.sub(r"[・／]?\s*\d+\s*月\s*(上旬|中旬|下旬)予定", "", t)
    t = re.sub(r"[・／]?\s*(日付は)?要確認", "", t)
    t = re.sub(r"（\s*）", "", t).replace("（・", "（").replace("・）", "）").strip()
    return {**e, "title": t, "when": [f"{m}月", f"{part}（予定）"]}


def write_upcoming():
    items = []
    if os.path.exists(EVENTS_JS):
        s = open(EVENTS_JS, encoding="utf-8").read()
        for m in re.finditer(r'\{\s*date:\s*"([\d-]+)",\s*artist:\s*"Ado",\s*title:\s*"((?:[^"\\]|\\.)*)",\s*kind:\s*"(\w+)"', s):
            d, t, k = m.group(1), json.loads('"' + m.group(2) + '"'), m.group(3)
            if k == "anniv":
                continue
            items.append({"date": d, "title": t, "kind": k})
    items.sort(key=lambda e: e["date"])
    items = [vague(e) for e in items]
    open(os.path.join(OUT, "upcoming.js"), "w", encoding="utf-8").write(
        "window.ADO_UPCOMING=" + json.dumps(items, ensure_ascii=False) + ";\n")
    return len(items)


def build():
    if os.path.exists(OUT):
        for n in os.listdir(OUT):
            p = os.path.join(OUT, n)
            if n == "CNAME":
                continue
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    # 画像ファイルは置かない（公式素材はコピーしない・AI 画像は置かない 2026-10-29）
    n_up = write_upcoming()

    # トップ
    era_cards = []
    for e in ERAS:
        n = sum(1 for x in T if era_of(x["date"]) == e)
        era_cards.append(f'<a class="era" href="{{R}}era/{e[0]}.html">{thumb(e[5])}'
                         f'<div class="t"><span class="n">{n} のできごと</span><b>{e[1]}</b><small>{e[2]}</small></div></a>')
    year_cards = "".join(f'<a href="{{R}}year/{y}.html">{y}<small>{sum(1 for x in T if x["date"][:4] == y)} 件</small></a>' for y in YEARS)
    # 活動のあしあと（年ごとのできごと数とライブ公演数）
    mx = max(sum(1 for x in T if x["date"][:4] == y) for y in YEARS)
    bars = ""
    bars_n = []
    for y in YEARS:
        bars_n.append(y)
        tot = sum(1 for x in T if x["date"][:4] == y); lv = sum(1 for x in T if x["date"][:4] == y and x["cat"] == "live")
        bars += (f'<a class="br" href="{{R}}year/{y}.html"><span class="by">{y}</span><span class="bt"><i class="b1" style="--w:{tot / mx * 100:.1f}%;--d:{len(bars_n) * 0.07:.2f}s"></i>'
                 f'<i class="b2" style="--w:{lv / mx * 100:.1f}%;--d:{len(bars_n) * 0.07 + 0.25:.2f}s"></i></span><span class="bn">{tot}<small>（ライブ {lv}）</small></span></a>')
    n_live = sum(1 for x in T if x["cat"] == "live")
    activity = (f'<section class="glass"><h2 class="sec-t">活動のあしあと</h2><p class="lead" style="margin-bottom:10px">これまでのできごと {len(T)} 件、ライブ・フェス出演 {n_live} 公演。'
                f'年ごとにどれだけ動いてきたかを並べました（水色ができごと全体、紺がライブ公演）。</p><div class="bars" id="bars">{bars}</div></section>'
                '<script>(function(){var b=document.getElementById("bars");if(!b)return;function go(){b.classList.add("on")}'
                'if(!("IntersectionObserver" in window)||matchMedia("(prefers-reduced-motion: reduce)").matches){go();return}'
                'var o=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){go();o.disconnect()}})},{threshold:.25});o.observe(b)})()</script>')
    recent = [e for e in T if e["date"] <= TODAY][-6:][::-1]
    body = f"""<section><h1>ようこそ、ワクワク秘密基地へ！</h1>
<p class="lead">見に来てくださって、ありがとうございます。ここは、歌い手 Ado さんの「これまで」をぜんぶ並べた、ファン手づくりの非公式の秘密基地です。</p>
<p class="lead" style="margin-top:8px">2017年1月、ニコニコ動画に投稿された「君の体温」の歌ってみたが、すべての始まりでした。そこから「うっせぇわ」での衝撃のデビュー、ウタとして歌った『ONE PIECE FILM RED』、国立競技場、世界をめぐるツアー、そして日産スタジアムへ。顔を出さずに、声だけで世界に届いた歩みを、ライブは1公演ずつ、歌ってみたは1曲ずつ、できごとの日付どおりに書きとめています。曲を生んだボカロ P・作詞作曲家、MV を手がけたイラストレーターや映像作家の皆さんの名前も、できるだけ一緒に。</p>
<p class="lead" style="margin-top:8px">年表は毎月、新しいできごとを書き足していきます。あなたが Ado さんを好きになったきっかけの曲は、どれでしたか？</p></section>
{upcoming_box(5)}
{activity}
<section><h2 class="sec-t">時代でたどる Ado の歩み</h2><div class="eras">{"".join(era_cards)}</div></section>
<section><h2 class="sec-t">最近のできごと</h2>{timeline(recent, by_year=False)}
<p style="margin:6px 0 0;text-align:right"><a href="{{R}}timeline.html">全部の年表を見る →</a></p></section>
<section><h2 class="sec-t">年でたどる</h2><div class="years">{year_cards}</div></section>"""
    top = ["うっせぇわ", "新時代", "唱", "踊", "ギラギラ", "ルル", "エルフ", "ビバリウム"]
    mosaic = '<div class="mosaic">' + "".join(
        f'<a href="{watch(MV[k]["id"])}" target="_blank" rel="noopener" title="{esc(MV[k]["title"])}"><img src="{thumb_url(MV[k]["id"])}" alt="{esc(MV[k]["title"])}"></a>'
        for k in top if k in MV) + "</div>"
    page("index.html", NAME, "歌い手 Ado さんの歩みを、あなたの思い出と一緒にたどれる非公式ファンサイト。ニコニコ動画の歌ってみた時代から今までを年表に。毎月のイベントごとに更新。", body, hero=f'<div class="htxt"><b>{esc(NAME)}</b><p>Ado さんの歩みを、ニコニコ動画の歌ってみた時代から今まで年表にまとめた非公式ファンサイトです。毎月書き足しています。</p></div>' + mosaic)

    # 全年表
    jump = " ".join(f'<a href="#y{y}">{y}</a>' for y in YEARS)
    page("timeline.html", "全部の年表", "Ado さんの活動を最初の歌ってみたから最新ニュースまで、すべて時系列で。",
         f'<section><h1>全部の年表</h1><p class="lead">Ado さんの歩みを、最初から通してたどれます。黄色い印は特に大きなできごとです。 年へジャンプ: {jump}</p></section><section>{timeline(T)}</section>',
         crumb=["全部の年表"])

    # 時代ページ
    for i, e in enumerate(ERAS):
        ev = [x for x in T if era_of(x["date"]) == e]
        pv = f'<a href="{e[0] and ERAS[i-1][0]}.html">← {ERAS[i-1][1]}</a>' if i else "<span></span>"
        nx = f'<a href="{ERAS[i+1][0]}.html">{ERAS[i+1][1]} →</a>' if i + 1 < len(ERAS) else "<span></span>"
        page(f"era/{e[0]}.html", e[1], f"Ado さんの「{e[1]}」— {e[2]}の時代を年表でたどります。",
             f'<section><a href="{watch(MV[e[5]]["id"])}" target="_blank" rel="noopener">{thumb(e[5])}</a><p class="credit">画像: 「{esc(MV[e[5]]["title"])}」MV のサムネイル（YouTube・Ado 公式チャンネル）</p><h1 style="margin-top:14px">{e[1]}</h1><p class="lead">{e[2]}</p></section>'
             f'<section>{timeline(ev)}<div class="pager">{pv}{nx}</div></section>', crumb=[e[1]])

    # 年ページ
    for i, y in enumerate(YEARS):
        ev = [x for x in T if x["date"][:4] == y]
        pv = f'<a href="{YEARS[i-1]}.html">← {YEARS[i-1]}年</a>' if i else "<span></span>"
        nx = f'<a href="{YEARS[i+1]}.html">{YEARS[i+1]}年 →</a>' if i + 1 < len(YEARS) else "<span></span>"
        page(f"year/{y}.html", f"{y}年の Ado", f"{y}年の Ado さんのできごと（{len(ev)}件）を年表で。",
             f'<section><h1>{y}年の Ado</h1><p class="lead">{len(ev)} 件のできごと</p><p class="ys2">{year_stats(y)}</p></section>'
             f'<section>{timeline(ev, by_year=False)}<div class="pager">{pv}{nx}</div></section>', crumb=[f"{y}年"])

    # カテゴリページ
    groups = {"release": {"release", "feat", "book", "cover"}, "live": {"live"}, "tieup": {"tieup", "media", "award"}}
    leads = {"release": "Ado さんの歌声が届けられた作品を、順にたどれます。配信シングル・アルバム・客演・歌ってみた・本のできごと。", "live": "あの日の会場の記憶を、もう一度たどれます。ワンマンライブ・ツアー・フェス出演の記録。",
             "tieup": "あの作品で出会った一曲に、また会えます。映画・アニメ・ドラマ・CM のタイアップ（タイアップ先の公式動画つき）、テレビ・ラジオ出演、受賞と記録。"}
    for k, t in CAT_PAGES:
        ev = [x for x in T if x["cat"] in groups[k] or (k == "tieup" and x.get("tieup"))]
        page(f"{k}.html", t, f"Ado さんの{t}の年表。{leads[k]}",
             f'<section><h1>{t}</h1><p class="lead">{leads[k]}</p></section><section>{timeline(ev)}</section>', crumb=[t])

    # MV ギャラリー
    sec = []
    def gcard(m):
        href, src, svc = link_of(m)
        by = f'<small style="display:block;font-weight:400;color:var(--sub)">{esc(m["by"])}</small>' if m.get("by") else ""
        nl = f' ／ <a href="{nico_url(m["nico"])}" target="_blank" rel="noopener" style="font-weight:400;font-size:12.5px">ニコニコ</a>' if m.get("id") and m.get("nico") else ""
        k = next((kk for kk, mm in MV.items() if mm is m), None)
        return f'<div><a href="{href}" target="_blank" rel="noopener"><img src="{src}" alt="" loading="lazy">{esc(m["title"])}</a>{by}<small style="color:var(--sub);font-size:12px">{svc}{nl}</small>{vline(m)}{credit_line(k) if k else ""}</div>'
    for kind, lead in [("オリジナル", "オリジナル曲の MV"), ("ウタ", "映画『ONE PIECE FILM RED』ウタの歌唱曲"),
                       ("ライブ映像", "公式のライブ映像（押すと YouTube で開きます）"), ("feat", "feat.・客演（ボカロP・アーティストの公式動画）"), ("歌ってみた", "歌ってみた・カバー"),
                       ("ニコニコのみ", "ニコニコ動画だけの歌ってみた")]:
        seen, ms = set(), []
        for m in sorted((m for m in MV.values() if m["kind"] == kind),
                        key=lambda m: min(m.get("nico_date") or "9", m.get("yt_date") or "9") if kind in ("歌ってみた", "ニコニコのみ") else (m.get("live_date") or "9") if kind == "ライブ映像" else ""):
            vid = m.get("id") or m.get("nico")
            if vid not in seen:
                seen.add(vid); ms.append(m)
        cards = "".join(gcard(m) for m in ms)
        sec.append(f'<section><h2 class="sec-t">{lead}</h2><div class="mvgrid">{cards}</div></section>')
    page("mv.html", "MV ギャラリー", "Ado さんの MV を、YouTube 公式チャンネルへのリンクでまとめました。",
         '<section><h1>MV ギャラリー</h1><p class="lead">Ado さんの歌声と、映像・イラストで曲の世界を形にした作り手の皆さんの表現を、まとめて楽しめます。サムネイルを押すと、YouTube（Ado 公式チャンネル・各アーティスト公式）またはニコニコ動画で動画が開きます。あなたのお気に入りの MV は、どれですか？</p></section>' + "".join(sec),
         crumb=["MV ギャラリー"])

    # 公式 X まとめ
    xs = [e for e in T if e.get("x")][::-1]
    cards = "".join(f'<div><h3>{fmt(e["date"])}｜{esc(e["title"])}</h3>{x_embed(e["x"])}</div>' for e in xs)
    page("x.html", "公式Xまとめ", "Ado さん・Ado Staff の公式 X から、節目のポストを埋め込みでまとめました。",
         '<section><h1>公式Xまとめ</h1><p class="lead">節目の瞬間を、公式の言葉でふり返れます。デビュー・ライブ・ツアーなど節目のポストを、X の埋め込みで並べています。最新の情報は '
         '<a href="https://x.com/ado1024imokenp" target="_blank" rel="noopener">@ado1024imokenp</a> と '
         '<a href="https://x.com/ado_staff" target="_blank" rel="noopener">@ado_staff</a> をご覧ください。</p></section>'
         f'<section><div class="xgrid">{cards}</div></section>', crumb=["公式Xまとめ"])

    # 歌ってみた まとめ
    cov = [e for e in T if e["cat"] == "cover" or (e["cat"] == "niconico" and e.get("videos"))]
    cyears = sorted({e["date"][:4] for e in cov})
    blocks, n_nico_only, n_both = [], 0, 0
    for y in cyears:
        cards = []
        for e in [x for x in cov if x["date"][:4] == y]:
            ms = [MV[k] for k in e.get("videos", []) if k in MV]
            if not ms:
                continue
            m0 = ms[0]
            _, src, _ = link_of(m0)
            links, has_y, has_n = [], False, False
            for m in ms:
                lab = "" if len(ms) == 1 else re.sub(r".*?（(.+)）$", r" \1", next((k for k in e["videos"] if MV.get(k) is m), ""))
                lab = lab if lab.startswith(" ") else ""
                if m.get("id"):
                    links.append(f'<a class="y" href="{watch(m["id"])}" target="_blank" rel="noopener">YouTube{esc(lab)}</a>'); has_y = True
                if m.get("nico"):
                    links.append(f'<a class="n" href="{nico_url(m["nico"])}" target="_blank" rel="noopener">ニコニコ{esc(lab)}</a>'); has_n = True
            typ = "both" if has_y and has_n else ("nico" if has_n else "yt")
            n_nico_only += typ == "nico"; n_both += typ == "both"
            name = re.sub(r"^.*?「(.+)」.*$", r"\1", e["title"])
            tag = '<span class="tag">ニコニコのみ</span>' if typ == "nico" else ""
            cards.append(f'<div class="c" data-t="{typ}"><img src="{src}" alt="" loading="lazy"><div class="b"><b>{esc(name)}{tag}</b>'
                         f'<span class="d">{fmt(e["date"])} 初投稿</span>{"".join(vline(m) for m in ms)}<div class="ln">{"".join(links)}</div></div></div>')
        blocks.append(f'<section class="yb"><h2 class="yr" id="c{y}">{y}年 <small style="font-size:14px;color:var(--sub)">{len(cards)} 曲</small></h2><div class="cv">{"".join(cards)}</div></section>')
    total = len(cov)
    jump = " ".join(f'<a href="#c{y}">{y}</a>' for y in cyears)
    page("covers.html", "歌ってみた まとめ", f"Ado さんの歌ってみた {total} 曲を、ニコニコ動画・YouTube に最初に投稿された順にまとめました。",
         f'''<section><h1>歌ってみた まとめ</h1><p class="lead">Ado さんの歌声の原点を、あなたも一緒にたどれます。2017年の初投稿「君の体温」から今まで、Ado さんがニコニコ動画・YouTube に投稿した歌ってみたを、最初に投稿された日の順に並べました。原曲を生んだボカロP・作り手の皆さんにも感謝を込めて。ボタンを押すと各サービスの動画が開きます。あなたが最初に聴いた一曲は、どれですか？</p>
<div class="stats"><div><b>{total}</b>曲</div><div><b>{n_both}</b>両方に投稿</div><div><b>{n_nico_only}</b>ニコニコのみ</div><div><b>{cyears[0]}〜{cyears[-1]}</b>投稿年</div></div>
<div class="flt"><button class="on" data-f="all">すべて</button><button data-f="nico">ニコニコのみ</button><button data-f="both">両方にある</button><button data-f="yt">YouTube のみ</button></div>
<p style="margin:10px 0 0;font-size:14px">年へジャンプ: {jump}</p></section>
{"".join(blocks)}
<script>document.querySelectorAll('.flt button').forEach(function(b){{b.onclick=function(){{document.querySelectorAll('.flt button').forEach(function(x){{x.classList.toggle('on',x===b)}});var f=b.dataset.f;
document.querySelectorAll('.cv .c').forEach(function(c){{c.style.display=(f==='all'||c.dataset.t===f)?'':'none'}});
document.querySelectorAll('.yb').forEach(function(s){{s.style.display=[].some.call(s.querySelectorAll('.c'),function(c){{return c.style.display!=='none'}})?'':'none'}})}}}})</script>''',
         crumb=["歌ってみた まとめ"])

    # 再生回数
    GRP = {"オリジナル": ("orig", "オリジナル"), "ウタ": ("orig", "ウタ"), "歌ってみた": ("cover", "歌ってみた"), "ニコニコのみ": ("cover", "歌ってみた"), "feat": ("feat", "客演")}
    seen, vs = set(), []
    for k, m in MV.items():
        vid = m.get("id") or m.get("nico")
        if m["kind"] not in GRP or vid in seen or not (vc(m, "yt") or vc(m, "nico")):
            continue
        seen.add(vid)
        vs.append((re.sub(r"^cover:", "", k), m, vc(m, "yt"), vc(m, "nico")))
    vs.sort(key=lambda x: (-x[2], -x[3]))
    if vs:
        rows = ""
        for nm, m, y, n in vs:
            g, gl = GRP[m["kind"]]
            nums = (f'<a href="{watch(m["id"])}" target="_blank" rel="noopener"><small>YouTube</small>{man(y)}</a>' if y else "") + \
                   (f'<a href="{nico_url(m["nico"])}" target="_blank" rel="noopener"><small>ニコニコ</small>{man(n)}</a>' if n else "")
            rows += (f'<li data-g="{g}" data-y="{y}" data-n="{n}"><span class="no"></span><img src="{thumb_url(m["id"], "mqdefault") if m.get("id") else m["nico_thumb"]}" alt="" loading="lazy">'
                     f'<span><b>{esc(nm)}</b><span class="tag">{gl}</span></span><span class="nums">{nums}</span></li>')
        # 次の節目: YouTube は 1000万回と 1 億回ごと（歌ってみたは 1000万回ごと）、ニコニコは 100万回ごと。節目の 8 割を超えたものだけ
        near = []
        for nm, m, y, n in vs:
            ty = (y // 10_000_000 + 1) * 10_000_000 if y < 10_000_000 or GRP[m["kind"]][0] == "cover" else (y // 100_000_000 + 1) * 100_000_000
            tn = (n // 1_000_000 + 1) * 1_000_000
            near += [(v / t, nm, GRP[m["kind"]][1], s, t, t - v) for v, t, s in ((y, ty, "YouTube"), (n, tn, "ニコニコ動画")) if v >= t * 0.8]
        near.sort(key=lambda x: -x[0])
        nearh = "".join(f"<li><b>{esc(a[1])}</b>（{a[2]}）— {a[3]}で {man(a[4])}まで あと {man(a[5])}</li>" for a in near[:8])
        cnt = lambda g, i, t: sum(1 for x in vs if (g is None or GRP[x[1]["kind"]][0] == g) and x[i] >= t)
        page("views.html", "再生回数の記録", f"Ado さんの MV・歌ってみた・客演 {len(vs)} 曲の YouTube とニコニコ動画の再生回数を、毎朝の数字で並べました。",
             f'''<section><h1>再生回数の記録</h1><p class="lead">あなたが聴いた一回も、この数字のどこかに入っています。Ado さんの MV・歌ってみた・客演 {len(vs)} 曲の、YouTube とニコニコ動画の再生回数です。曲を生んだ作り手の皆さんにも感謝を込めて。</p>
<div class="stats"><div><b>{cnt(None, 2, 100_000_000)}</b>曲が YouTube 1億回超え</div><div><b>{cnt("cover", 2, 10_000_000)}</b>曲の歌ってみたが YouTube 1000万回超え</div><div><b>{cnt(None, 3, 1_000_000)}</b>曲がニコニコ 100万回超え</div></div>
<p class="notice" style="margin-top:12px">{fmt(VIEWS["date"])} 時点。YouTube とニコニコ動画に表示されている数字を、毎朝記録しています。曲ごとに代表の動画 1 本の回数で、ライブ映像・ショート・別バージョンは足していません。</p></section>
{f'<section><h2 class="sec-t">🎉 もうすぐの節目</h2><ul class="nx">{nearh}</ul></section>' if nearh else ""}
<section><div class="flt" id="fg"><button class="on" data-f="all">すべて</button><button data-f="orig">オリジナル・ウタ</button><button data-f="cover">歌ってみた</button><button data-f="feat">客演</button></div>
<div class="flt" id="fs"><button class="on" data-s="y">YouTube の多い順</button><button data-s="n">ニコニコの多い順</button></div>
<ol class="vr" id="vr">{rows}</ol>
<p>あなたがいちばん多く再生した一曲は、どれですか？</p></section>
<script>(function(){{var ol=document.getElementById('vr'),L=[].slice.call(ol.children),g='all',s='y';
function go(){{var i=0;L.sort(function(a,b){{return b.dataset[s]-a.dataset[s]}}).forEach(function(e){{var ok=(g==='all'||e.dataset.g===g)&&+e.dataset[s]>0;e.style.display=ok?'':'none';if(ok)e.firstChild.textContent=++i;ol.appendChild(e)}})}}
function on(id,f){{[].forEach.call(document.querySelectorAll('#'+id+' button'),function(b){{b.onclick=function(){{[].forEach.call(b.parentNode.children,function(x){{x.classList.toggle('on',x===b)}});f(b);go()}}}})}}
on('fg',function(b){{g=b.dataset.f}});on('fs',function(b){{s=b.dataset.s}});go()}})()</script>''',
             crumb=["再生回数の記録"])

    # 雑誌インタビュー
    KC = {"表紙・巻頭": "#e0457b", "表紙": "#e0457b", "インタビュー": "#2f5bea", "対談": "#8b5cf6", "特集": "#ca8a04", "ライブレポート": "#16a34a"}
    myears = sorted({e["date"][:4] for e in MAGS})
    mblocks = []
    for y in myears:
        cards = []
        for e in [x for x in MAGS if x["date"][:4] == y]:
            grp = "cover" if "表紙" in e["kind"] else ("interview" if e["kind"] in ("インタビュー", "対談") else "other")
            dl = ("発売 " if e["on_sale"] else "公式 X で告知 ") + fmt(e["date"])
            btns = "".join(f'<button class="xbtn" data-x="{esc(u)}">{"Ado さんのポスト" if "ado1024imokenp" in u else "Ado Staff のポスト"}を表示</button>' for u in e["x"])
            cards.append(f'<div class="c" data-g="{grp}"><span class="k" style="--c:{KC.get(e["kind"], "#475569")}">{esc(e["kind"])}</span>'
                         f'<div class="mz">{esc(e["magazine"])}</div><div class="is">{esc(e["issue"])}</div><div class="dt2">{dl}</div>'
                         f'<p>{esc(e["note"])}</p>{btns}<div class="xwrap"></div></div>')
        mblocks.append(f'<section class="yb"><h2 class="yr" id="m{y}">{y}年 <small style="font-size:14px;color:var(--sub)">{len(cards)} 件</small></h2><div class="mg">{"".join(cards)}</div></section>')
    n_cover = sum(1 for e in MAGS if "表紙" in e["kind"])
    n_mag = len({e["magazine"] for e in MAGS})
    jump = " ".join(f'<a href="#m{y}">{y}</a>' for y in myears)
    page("magazines.html", "雑誌インタビュー", f"Ado さんの雑誌の表紙・インタビュー・対談 {len(MAGS)} 件を、Ado さん・Ado Staff の公式 X の告知からまとめました。",
         f'''<section><h1>雑誌インタビュー</h1><p class="lead">Ado さんの言葉に、誌面でもっと触れられます。Ado さん（@ado1024imokenp）と Ado Staff（@ado_staff）の公式 X で告知された、雑誌の表紙・インタビュー・対談をまとめました。ボタンを押すと、その公式ポストが X の埋め込みで表示されます。誌面の内容は各雑誌でお楽しみください。</p>
<div class="stats"><div><b>{len(MAGS)}</b>掲載</div><div><b>{n_cover}</b>表紙</div><div><b>{n_mag}</b>誌</div><div><b>{myears[0]}〜{myears[-1]}</b>年</div></div>
<div class="flt"><button class="on" data-f="all">すべて</button><button data-f="cover">表紙・巻頭</button><button data-f="interview">インタビュー・対談</button><button data-f="other">特集・ライブレポート</button></div>
<p style="margin:10px 0 0;font-size:14px">年へジャンプ: {jump}</p>
<p class="notice" style="margin-top:12px">発売日は公式の告知に書かれた日付です。「公式 X で告知」となっているものは、告知ポストの日付です。最新の情報は各雑誌の公式サイトでご確認ください。</p></section>
{"".join(mblocks)}
<script>document.querySelectorAll('.flt button').forEach(function(b){{b.onclick=function(){{document.querySelectorAll('.flt button').forEach(function(x){{x.classList.toggle('on',x===b)}});var f=b.dataset.f;
document.querySelectorAll('.mg .c').forEach(function(c){{c.style.display=(f==='all'||c.dataset.g===f)?'':'none'}});
document.querySelectorAll('.yb').forEach(function(s){{s.style.display=[].some.call(s.querySelectorAll('.c'),function(c){{return c.style.display!=='none'}})?'':'none'}})}}}});
document.querySelectorAll('.xbtn').forEach(function(b){{b.onclick=function(){{var w=b.parentNode.querySelector('.xwrap');if(b.dataset.done){{return}}b.dataset.done=1;b.textContent='表示しました';
var d=document.createElement('div');d.className='xpost';d.innerHTML='<blockquote class="twitter-tweet" data-lang="ja" data-dnt="true"><a href="'+b.dataset.x+'"></a></blockquote>';w.appendChild(d);
function go(){{window.twttr&&twttr.widgets?twttr.widgets.load(d):setTimeout(go,300)}}if(!window.__tw){{window.__tw=1;var s=document.createElement('script');s.src='https://platform.twitter.com/widgets.js';s.async=true;document.body.appendChild(s)}}go()}}}});</script>''',
         crumb=["雑誌インタビュー"])

    # グッズ一覧。販売中・これから・販売終了は、見る日の日付で JS が付ける（作った日のまま古くならないように）
    GK = {"live": ("ライブグッズ", "#e11d48"), "popup": ("POP-UP・展覧会", "#8b5cf6"), "collab": ("コラボ", "#ea580c"), "special": ("誕生日・記念", "#2f5bea")}

    def gcard(e):
        per = "".join(f'<li>{esc(p["l"])}: {(fmt(p["s"][:7]) if e.get("month") else fmt(p["s"])) + (("〜" + (fmt(p["e"])[5:] if p["e"][:4] == p["s"][:4] else fmt(p["e"]))) if p.get("e") and p["e"] != p["s"] else "")}</li>' for p in e["periods"])
        its = "".join(f'<li><span>{esc(i["n"])}{"<i>" + esc(i["t"]) + "</i>" if i.get("t") else ""}</span><b>{esc(i.get("p", ""))}</b></li>' for i in e["items"])
        src = "".join(f'<a href="{esc(u["u"])}" target="_blank" rel="noopener">{esc(u["l"])}</a>' for u in e["src"])
        pj = esc(json.dumps([[p["s"], p.get("e", "")] for p in e["periods"]]))
        note = f'<p>{esc(e["note"])}</p>' if e.get("note") else ""
        return (f'<div class="c" data-g="{e["kind"]}" data-p="{pj}"{" data-open=1" if e.get("open") else ""}><span class="st"></span>'
                f'<span class="k" style="--c:{GK[e["kind"]][1]}">{GK[e["kind"]][0]}</span><div class="mz">{esc(e["title"])}</div><div class="is">{esc(e["sub"])}</div>'
                f'<ul class="per">{per}</ul>{note}<details><summary>{len(e["items"])} 品の名前{"と価格" if any(i.get("p") for i in e["items"]) else ""}を見る</summary><ul class="it">{its}</ul></details><p class="src">{src}</p></div>')

    gyears = sorted({e["periods"][0]["s"][:4] for e in GOODS}, reverse=True)
    gblocks = "".join(f'<section class="yb"><h2 class="yr" id="g{y}">{y}年</h2><div class="mg">{"".join(gcard(e) for e in GOODS if e["periods"][0]["s"][:4] == y)}</div></section>' for y in gyears)
    n_items = sum(len(e["items"]) for e in GOODS)
    pens = [("2022年", "ローズペンライト", "喜劇・カムパネルラ", "4,500円"), ("2022〜2023年", "夜空を照らすペンライト", "蜃気楼", "4,500円"), ("2023年", "クールにキメてこっ★ペンライト", "マーズ", "4,500円"),
            ("2024年", "流石に多いカナ？でもかわいいでしょう？！ペンライト", "モナ・リザの横顔", "4,500円"), ("2025年〜", "大進化！割とデカいかも？！キラキラペンライト", "Hibana から歌ってみたツアー2027 まで", "6,500円")]
    penh = "".join(f'<li><b>{esc(n)}</b>（{esc(p)}）<br><small>{y}｜{esc(l)}</small></li>' for y, n, l, p in pens)
    page("goods.html", "グッズ一覧", f"Ado さんの公式グッズを、初ライブ「喜劇」から今のツアー・コラボまで {len(GOODS)} 企画、商品名・当時の価格・販売期間つきでまとめました。",
         f'''<section><h1>グッズ一覧（過去・現在）</h1><p class="lead">あのライブで買ったグッズの名前や、いま手に入るものがすぐ見つかります。ライブ・POP-UP・コラボ・誕生日の公式グッズを、公式発表の商品名と価格でまとめました。</p>
<div class="stats"><div><b>{len(GOODS)}</b>企画</div><div><b>{n_items}</b>品（のべ）</div><div><b>{gyears[-1]}〜{gyears[0]}</b>年</div></div>
<input class="gq" id="gq" type="search" placeholder="グッズの名前でさがす（例: ペンライト、はちゃん）" aria-label="グッズの名前でさがす">
<div class="flt" id="gs"><button class="on" data-s="all">すべての時期</button><button data-s="now">いま販売中</button><button data-s="next">これから</button><button data-s="end">過去のグッズ</button></div>
<div class="flt" id="gk"><button class="on" data-k="all">すべての種類</button>{"".join(f'<button data-k="{k}">{v[0]}</button>' for k, v in GK.items())}</div>
<p style="margin:10px 0 0;font-size:14px" id="gn" aria-live="polite">年へジャンプ: {" ".join(f'<a href="#g{y}">{y}</a>' for y in gyears)}</p>
<p class="notice" style="margin-top:12px">価格は発表当時の税込価格です（海外会場はドル）。「販売中」は発表された販売期間をもとにした表示で、売り切れのこともあります。グッズの写真は、各カードの公式ページで見られます。CD・映像作品は<a href="{{R}}release.html">リリース</a>にまとめています。確認日: {fmt(GOODS_CHECKED)}</p></section>
<section><h2 class="sec-t">ペンライトでたどる5本</h2><p>名前を並べると、そのときのツアーがよみがえります。2024年の「心臓」だけは公式ペンライトの販売がなく、来場者に貸し出された FreFlow（フリフラ）で客席が光りました。</p><ol class="nx">{penh}</ol></section>
<div class="gd" id="gd">{gblocks}</div><section id="g0" style="display:none"><p>見つかりませんでした。別の言葉や、「すべて」に戻してさがしてみてください。</p></section>
<section><p>一つひとつのグッズを形にしてきた Ado さん、ORIHARA さん、制作と販売に関わる皆さんに感謝しています。手元のグッズの名前を、上の検索でひとつ調べてみてください。</p><p>あなたがいちばん大切にしているグッズは、どれですか？</p></section>
<script>(function(){{var d=new Date(),z=function(n){{return('0'+n).slice(-2)}},t=d.getFullYear()+'-'+z(d.getMonth()+1)+'-'+z(d.getDate()),C=[].slice.call(document.querySelectorAll('#gd .c')),q=document.getElementById('gq'),S='all',K='all',
N=function(s){{return s.normalize('NFKC').toLowerCase().replace(/\\s/g,'')}};
C.forEach(function(c){{var p=JSON.parse(c.dataset.p),st=c.querySelector('.st'),now=p.some(function(x){{return x[0]<=t&&(x[1]?t<=x[1]:!!c.dataset.open)}}),f=p.filter(function(x){{return x[0]>t}}).sort()[0];
c.dataset.s=now?'now':f?'next':'end';st.textContent=now?'販売中':f?(+f[0].slice(5,7))+'/'+(+f[0].slice(8))+' から':'販売終了';st.className='st '+c.dataset.s;
if(c.dataset.g==='collab'&&/推し旅/.test(c.querySelector('.mz').textContent))st.textContent=now?'開催中':f?st.textContent:'終了';
c._h=N(c.querySelector('.mz').textContent+c.querySelector('.is').textContent);c._i=[].map.call(c.querySelectorAll('.it li'),function(l){{return[l,N(l.textContent)]}})}});
function go(){{var w=N(q.value),n=0;C.forEach(function(c){{var h=0;c._i.forEach(function(x){{var o=!!w&&x[1].indexOf(w)>=0;x[0].classList.toggle('hit',o);if(o)h++}});
var ok=(S==='all'||c.dataset.s===S)&&(K==='all'||c.dataset.g===K)&&(!w||h||c._h.indexOf(w)>=0);c.style.display=ok?'':'none';c.querySelector('details').open=!!(w&&h);if(ok)n++}});
[].forEach.call(document.querySelectorAll('#gd .yb'),function(s){{s.style.display=[].some.call(s.querySelectorAll('.c'),function(c){{return c.style.display!=='none'}})?'':'none'}});document.getElementById('g0').style.display=n?'none':''}}
[['gs','s'],['gk','k']].forEach(function(a){{var bs=document.querySelectorAll('#'+a[0]+' button');[].forEach.call(bs,function(b){{b.onclick=function(){{[].forEach.call(bs,function(x){{x.classList.toggle('on',x===b)}});if(a[1]==='s')S=b.dataset.s;else K=b.dataset.k;go()}}}})}});
q.oninput=go}})()</script>''',
         crumb=["グッズ一覧"])

    # 予定
    page("schedule.html", "これからの予定", "Ado さんのこれからのライブ・リリース・テレビ出演などの予定。毎週更新。",
         '<section><h1>これからの予定</h1><p class="lead">次に Ado さんの歌声に会える日が、ひと目でわかります。ライブ・リリース・放送・チケットの予定をまとめています。</p></section>'
         + upcoming_box(60, "予定一覧", more=False), crumb=["これからの予定"])

    # この基地について
    page("about.html", "この基地について", "Ado 非公式ワクワク秘密基地について、運営方針とプライバシーポリシー。", """<section><h1>この基地について</h1>
<p>「Ado 非公式ワクワク秘密基地」は、Ado さんの歩みを、ファンのあなたが好きなときにたどれるようにつくった<b>非公式</b>のファンサイトです。Ado さん本人、所属事務所（クラウドナイン）、レーベル（ユニバーサル ミュージック）とは一切関係ありません。</p>
<h2>このサイトでやっていること</h2><ul>
<li>ニコニコ動画の歌ってみた時代から今までのできごとを、年表にまとめています</li>
<li>毎月、前の月のできごとを書き足します。これからの予定は毎週更新します</li>
<li>MV・歌ってみたの再生回数（YouTube・ニコニコ動画）を、毎朝記録しています</li>
<li>ライブやコラボの公式グッズを、公式発表の商品名・価格・販売期間でまとめています</li>
<li>情報は公式発表・報道・Wikipedia などの公開情報をもとにしています。まちがいに気づいたときは直します</li></ul>
<h2>やらないこと</h2><ul>
<li>広告・アフィリエイトは載せません</li>
<li>歌詞の引用、公式の写真・イラスト・ロゴの複製・転載はしません。画像は、YouTube 公式チャンネル・各アーティスト公式・ニコニコ動画の動画サムネイル（各サービスから直接表示し、動画にリンク）と、Ado さん・Ado Staff の公式 X ポストの埋め込みだけです。権利は各権利者に帰属します</li>
<li>うわさ話や私生活に関することは書きません</li></ul>
<h2>AI の使い方と、お問い合わせ</h2>
<p>年表・紹介文の下書きにAIを使い、内容は運営者が公式の発表で確かめています。画像はアーティスト・作り手への敬意から、公式の埋め込みとサムネイルだけを使い、AIで作った絵は置いていません。</p>
<p>削除のご依頼や誤りのご指摘は、<a href="https://x.com/masabee1029" target="_blank" rel="noopener">X @masabee1029</a> の DM（ダイレクトメッセージ）でお知らせください。すぐに対応します。</p>
<h2>見に来てくださって、ありがとうございます</h2>
<p>歌声ひとつで道を切りひらいてきた Ado さん、その曲を生んだ作詞・作曲のクリエイター、MV を手がけた映像・イラストの作り手の皆さん、そして応援を続けるファンの皆さんに、心から感謝しています。この基地が、あなたの「好き」をもう一度たしかめる場所になればうれしいです。</p>
<p>あなたの好きな Ado さんの曲は、何ですか？</p>
<h2>プライバシーポリシー</h2>
<p>動画のサムネイルは YouTube（Google）・ニコニコ動画、公式ポストは X の埋め込みを使っているため、それぞれのサービスが Cookie などで情報を取得する場合があります。アクセスの傾向を知るために Google アナリティクスを使っています。Cookie を使って匿名のアクセス情報を集めますが、個人を特定する情報は集めません。ブラウザの設定で Cookie を無効にできます。</p>
<h2>参考にしている情報源</h2><ul>
<li><a href="https://www.universal-music.co.jp/ado/" target="_blank" rel="noopener">Ado - UNIVERSAL MUSIC JAPAN</a></li>
<li><a href="https://cloud9pro.co.jp/artist/profile/ado/" target="_blank" rel="noopener">株式会社クラウドナイン アーティストプロフィール</a></li>
<li><a href="https://ja.wikipedia.org/wiki/Ado" target="_blank" rel="noopener">Ado - Wikipedia</a></li>
<li>音楽ナタリー、THE FIRST TIMES などの音楽ニュース</li></ul></section>""", crumb=["この基地について"])

    # sitemap / robots
    sm = "".join(f"<url><loc>{SITE}{'' if p == 'index.html' else p}</loc><lastmod>{TODAY}</lastmod></url>" for p in PAGES)
    open(os.path.join(OUT, "sitemap.xml"), "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    print(f"built {len(PAGES)} pages, {len(T)} timeline events, {n_up} upcoming")


PAGES = []

# ---------- スクロールで現れる動き（2026-11-05 本人指示「今季アニメみたいなアニメーションを他のページ・他のサイトにも。同じに見えないように」） ----------
# サイトごとに動きの種類（FX_VARIANT）を変えている。書き出した全 HTML の </body> の前に 1 回だけ入れる。
# 動きを減らす設定の人・JS が動かない環境では何も隠さない。
FX_CSS = {
 "rise":   ".fx{opacity:0;transform:translateY(26px);filter:blur(4px)}.fx.fx-in{opacity:1;transform:none;filter:none;transition:opacity .7s ease,transform .8s cubic-bezier(.2,.8,.2,1),filter .7s ease}",
 "neon":   ".fx{opacity:0;transform:scale(.94)}.fx.fx-in{opacity:1;transform:none;transition:opacity .45s ease,transform .5s cubic-bezier(.3,1.4,.5,1);animation:fxglow 1.2s ease .1s}@keyframes fxglow{0%,100%{box-shadow:none}35%{box-shadow:0 0 0 2px var(--accent,#c4f),0 0 22px var(--accent,#c4f)}}",
 "stamp":  ".fx{opacity:0;transform:rotate(-3deg) scale(1.08)}.fx.fx-in{opacity:1;transform:none;transition:opacity .35s ease,transform .55s cubic-bezier(.3,1.6,.5,1)}",
 "slideL": ".fx{opacity:0;transform:translateX(-38px)}.fx.fx-in{opacity:1;transform:none;transition:opacity .6s ease,transform .7s cubic-bezier(.2,.8,.2,1)}",
 "slideR": ".fx{opacity:0;transform:translateX(30px)}.fx.fx-in{opacity:1;transform:none;transition:opacity .5s ease,transform .6s cubic-bezier(.2,.8,.2,1)}",
 "wipe":   ".fx{clip-path:inset(0 100% 0 0)}.fx.fx-in{clip-path:inset(0 0 0 0);transition:clip-path .8s cubic-bezier(.65,0,.35,1)}",
 "zoom":   ".fx{opacity:0;transform:scale(.88)}.fx.fx-in{opacity:1;transform:none;transition:opacity .5s ease,transform .6s cubic-bezier(.2,.9,.3,1.2)}",
 "paper":  ".fx{opacity:0;transform:translateY(-32px) rotate(2.5deg)}.fx.fx-in{opacity:1;transform:none;transition:opacity .4s ease,transform .75s cubic-bezier(.34,1.56,.64,1)}",
 "calm":   ".fx{opacity:0;transform:translateY(12px)}.fx.fx-in{opacity:1;transform:none;transition:opacity 1s ease,transform 1s ease}",
 "heart":  ".fx{opacity:0;transform:scale(.78)}.fx.fx-in{opacity:1;transform:none;transition:opacity .4s ease,transform .6s cubic-bezier(.3,1.8,.5,1)}",
 "skew":   ".fx{opacity:0;transform:translateY(34px) skewY(4deg)}.fx.fx-in{opacity:1;transform:none;transition:opacity .4s ease,transform .5s cubic-bezier(.2,.9,.2,1)}",
 "mist":   ".fx{opacity:0;filter:blur(10px)}.fx.fx-in{opacity:1;filter:none;transition:opacity 1.1s ease,filter 1.2s ease}",
 "curtain":".fx{clip-path:inset(0 50% 0 50%);opacity:.2}.fx.fx-in{clip-path:inset(0 0 0 0);opacity:1;transition:clip-path .75s cubic-bezier(.7,0,.3,1),opacity .5s ease}",
 "ink":    ".fx{opacity:0;filter:blur(3px) saturate(0)}.fx.fx-in{opacity:1;filter:none;transition:opacity 1.3s ease,filter 1.6s ease}",
 "bloom":  ".fx{opacity:0;transform:scale(1.06) rotate(-1deg);filter:blur(3px)}.fx.fx-in{opacity:1;transform:none;filter:none;transition:opacity .8s ease,transform .9s ease,filter .9s ease}",
}
def fx_snippet(variant, sel, step=70):
    return ('<style id="fx-css">@media (prefers-reduced-motion:no-preference){%s}</style>'
            '<script id="fx-js">(function(){if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;'
            'var L=[].slice.call(document.querySelectorAll(%s));if(!L.length)return;L.forEach(function(el){el.classList.add("fx")});'
            # 2026-11-05: IntersectionObserver の合図が届かず透明のまま残る環境があったため、位置を直接見て出す
            'function chk(){var h=window.innerHeight||document.documentElement.clientHeight;if(!h)return;var n=0;'
            'L=L.filter(function(t){if(t.getBoundingClientRect().top<h*.94){t.style.transitionDelay=Math.min(n++,6)*%d+"ms";t.classList.add("fx-in");'
            'setTimeout(function(){t.style.transitionDelay=""},1600);return false}return true});'
            'if(!L.length){removeEventListener("scroll",chk);removeEventListener("resize",chk)}}'
            'addEventListener("scroll",chk,{passive:true});addEventListener("resize",chk);addEventListener("load",chk);setTimeout(chk,60);setTimeout(chk,800)})()</script>') % (FX_CSS[variant], json.dumps(sel), step)
def fx_inject(out_dir, variant, sel):
    """書き出した HTML 全部に動きを入れる（もう入っていれば入れ直す）"""
    snip = fx_snippet(variant, sel); n = 0
    for root, _, files in os.walk(out_dir):
        for f in files:
            if not f.endswith(".html"): continue
            p = os.path.join(root, f); s = open(p, encoding="utf-8").read()
            if "</body>" not in s or 'http-equiv="refresh"' in s: continue
            s = re.sub(r'<style id="fx-css">.*?</script>', "", s, flags=re.S)
            s = s.replace("</body>", snip + "</body>", 1)
            open(p, "w", encoding="utf-8").write(s); n += 1
    print("fx:", variant, n, "pages")


if __name__ == "__main__":
    build()
    fx_inject(OUT, 'skew', 'main li.ev, main a.mv, main h2.yr, main h2.sec-t, main .xpost, main p.lead, main img.pic, main a.cc, main a.bar, main a.pc, main .c')
