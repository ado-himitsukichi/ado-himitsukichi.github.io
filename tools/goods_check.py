#!/usr/bin/env python3
"""グッズ一覧（data/goods.json）の週次点検。
  new   クラウドナインのお知らせ（Ado タグ）のうち、まだ見ていないものと、販売状況を確認し直す企画を出す
  done  goods.json の形を点検し、確認日を今日にして、new で出たお知らせを「見た」と記録する（new のあとに実行）
"""
import datetime, html, json, pathlib, re, subprocess, sys

D = pathlib.Path(__file__).resolve().parent.parent / "data"
GOODS, SEEN, PEND = D / "goods.json", D / "goods_seen.json", D / "raw" / "goods_pending.json"
TAG = "https://cloud9pro.co.jp/tag/ado/"
today = datetime.date.today().isoformat()


def fetch(page):
    r = subprocess.run(["curl", "-sfL", "-m", "30", "--retry", "2", TAG + (f"page/{page}/" if page > 1 else "")], capture_output=True)
    if r.returncode:
        sys.exit(f"NG: お知らせ {page} ページ目を読めませんでした（curl {r.returncode}）")
    s, out = r.stdout.decode("utf-8", "replace"), {}
    for m in re.finditer(r'<a[^>]+href="https://cloud9pro\.co\.jp/news/p/(\d+)/?"[^>]*>(.*?)</a>', s, re.S):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m[2]))).strip()
        if t:
            out[m[1]] = t
    if not out:
        sys.exit("NG: お知らせを 1 件も読み取れませんでした（ページの作りが変わった可能性）")
    return out


def check(d):
    err, seen = [], set()
    iso = lambda x: bool(re.fullmatch(r"\d{4}-\d\d-\d\d", x or "")) and bool(datetime.date.fromisoformat(x))
    for g in d["goods"]:
        t = g.get("title", "（題名なし）")
        if t in seen: err.append(f"{t}: 題名が重複")
        seen.add(t)
        if g.get("kind") not in ("live", "popup", "collab", "special"): err.append(f"{t}: kind が不正")
        if not all(g.get(k) for k in ("title", "sub", "periods", "items", "src")): err.append(f"{t}: 空の項目がある")
        for p in g.get("periods", []):
            try:
                if not p.get("l") or not iso(p.get("s")) or ("e" in p and (not iso(p["e"]) or p["e"] < p["s"])): raise ValueError
            except ValueError:
                err.append(f"{t}: 期間が不正 {p}")
        names = [i.get("n") for i in g.get("items", [])]
        if not all(names) or len(set(names)) != len(names): err.append(f"{t}: 品名が空か重複")
        if not all(u.get("l") and u.get("u", "").startswith("https://") for u in g.get("src", [])): err.append(f"{t}: 出典が不正")
    return err


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    d = json.loads(GOODS.read_text())
    seen = set(json.loads(SEEN.read_text())) if SEEN.exists() else set()
    if cmd == "new":
        new = {}
        for page in range(1, 11):
            fresh = {k: v for k, v in fetch(page).items() if k not in seen}
            new.update(fresh)
            if not fresh: break
        else:
            print("注意: 10 ページ見ても新着が続いています。残りは次の new で出ません。手で確かめてください")
        PEND.parent.mkdir(exist_ok=True)
        PEND.write_text(json.dumps(sorted(new, key=int)))
        print(f"■ まだ見ていないお知らせ {len(new)} 件")
        for k in sorted(new, key=int): print(f"  https://cloud9pro.co.jp/news/p/{k}/ {new[k]}")
        print("■ 販売状況を確認し直す企画（終了日が未定、またはこれから・期間中）")
        for g in d["goods"]:
            if g.get("open") or any(p.get("e", "") >= today or p["s"] > today for p in g["periods"]):
                print("  " + g["title"], *(u["u"] for u in g["src"]))
    elif cmd == "done":
        if not PEND.exists(): sys.exit("NG: 先に new を実行してください")
        err = check(d)
        if err: sys.exit("NG:\n" + "\n".join(err))
        d["checked"] = today
        GOODS.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        SEEN.write_text(json.dumps(sorted(seen | set(json.loads(PEND.read_text())), key=int)) + "\n")
        PEND.unlink()
        print(f"OK: {len(d['goods'])} 企画・のべ {sum(len(g['items']) for g in d['goods'])} 品（確認日 {today}）")
    else:
        sys.exit(__doc__)


main()
