#!/usr/bin/env python3
"""Gerador de carrosséis EletriGestor PRO (IG 1080x1350 / TikTok 1080x1920) e MS Manutenção (1080x1350).

Uso: python3 gen.py posts.json OUT_DIR [ids...]
posts.json: lista de {"id","brand":"eg"|"ms","slides":[...]}
Tipos de slide:
  cover {title (com *destaque*), sub, tag?, photo?}
  item  {n?, t, d}
  stat  {big, t, d}
  list  {t, items:[...]}
  photo {photo, t, d}
  cta   {t, d, btn?, small?}
Gera <id>_NN.jpg (IG/MS) e, para brand eg, <id_tt>_NN.jpg em OUT_DIR_TT (TikTok).
"""
import json, os, re, sys, html
from playwright.sync_api import sync_playwright

NBSP = " "

THEMES = {
    "eg": dict(bg="#0B0B0B", acc="#FFD400", txt="#FFFFFF", mute="#9A9A9A", soft="#D8D8D8", dot="#3A3A3A",
               card="rgba(255,255,255,.05)", cardb="rgba(255,255,255,.12)", btntxt="#0B0B0B"),
    "ms": dict(bg="#12275A", acc="#F45A1C", txt="#FFFFFF", mute="#B9C3DE", soft="#E3E8F4", dot="#3B4D80",
               card="rgba(255,255,255,.06)", cardb="rgba(255,255,255,.16)", btntxt="#FFFFFF"),
}

BOLT = '<svg viewBox="0 0 24 24" width="38" height="38"><path d="M13 2 4 14h7l-1 8 9-12h-7l1-8z" fill="{c}"/></svg>'


def fmt(s):
    s = s.replace("R$ ", "R$" + NBSP).replace("NBR ", "NBR" + NBSP).replace("(61) ", "(61)" + NBSP).replace(" kW", NBSP + "kW").replace(" V ", NBSP + "V ")
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return s.replace("\n", "<br>")


def css(t, H, tt):
    # zonas seguras do TikTok: topo ~180px e base ~420px ficam livres de texto importante
    top = 300 if tt else 230
    bottom = 460 if tt else 150
    return f"""
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:{H}px;font-family:'Inter',sans-serif;color:{t['txt']};background:{t['bg']};position:relative;overflow:hidden;white-space:normal}}
.bar{{position:absolute;top:0;left:0;right:0;height:14px;background:{t['acc']}}}
.head{{position:absolute;top:{150 if tt else 66}px;left:70px;right:70px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:20px}}
.logo{{width:64px;height:64px;border-radius:16px;background:{t['acc']};display:flex;align-items:center;justify-content:center}}
.brand b{{font-size:36px;font-weight:800;letter-spacing:-.5px}} .brand b span{{color:{t['acc']}}}
.brand small{{display:block;font-size:22px;color:{t['mute']};font-weight:500;margin-top:4px}}
.handle{{font-size:27px;color:{t['mute']};font-weight:600}}
.main{{position:absolute;left:80px;right:80px;top:{top}px;bottom:{bottom}px;display:flex;flex-direction:column;justify-content:center}}
.tag{{align-self:flex-start;color:{t['acc']};border:2px solid {t['acc']};border-radius:40px;padding:10px 26px;font-size:25px;font-weight:700;letter-spacing:1px;text-transform:uppercase;margin-bottom:34px}}
h1{{font-size:{92 if tt else 88}px;line-height:1.06;font-weight:900;letter-spacing:-2.5px}}
em{{font-style:normal;color:{t['acc']}}}
.sub{{font-size:40px;line-height:1.3;color:{t['mute']};margin-top:44px;font-weight:600}}
.num{{font-size:140px;font-weight:900;color:{t['acc']};line-height:1;letter-spacing:-4px}}
h2{{font-size:70px;line-height:1.1;font-weight:800;letter-spacing:-1.5px;margin-top:26px}}
.desc{{font-size:42px;line-height:1.38;color:{t['soft']};margin-top:38px}}
.desc strong{{color:{t['acc']};font-weight:700}}
.big{{font-size:150px;font-weight:900;color:{t['acc']};letter-spacing:-5px;line-height:1}}
ul{{list-style:none;margin-top:40px}} li{{font-size:40px;line-height:1.3;color:{t['soft']};padding:20px 0 20px 64px;position:relative;border-bottom:2px solid {t['cardb']}}}
li:before{{content:'';position:absolute;left:0;top:30px;width:30px;height:30px;border-radius:50%;background:{t['acc']}}}
.photo{{width:100%;height:{760 if tt else 640}px;border-radius:32px;object-fit:cover;margin-bottom:40px}}
.bgphoto{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:brightness(.35)}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(18,39,90,.55) 0%,rgba(18,39,90,.25) 40%,rgba(18,39,90,.92) 75%)}}
.btn{{margin-top:56px;align-self:flex-start;background:{t['acc']};color:{t['btntxt']};font-weight:800;font-size:40px;border-radius:22px;padding:28px 44px}}
.small{{font-size:30px;color:{t['mute']};margin-top:34px;line-height:1.4}}
.foot{{position:absolute;bottom:{400 if tt else 56}px;left:80px;right:80px;display:flex;align-items:center;justify-content:space-between}}
.dots{{display:flex;gap:14px;margin-left:{290 if not tt else 0}px}} .dots i{{width:14px;height:14px;border-radius:50%;background:{t['dot']}}} .dots i.on{{background:{t['acc']}}}
.swipe{{font-size:30px;color:{t['mute']};font-weight:600}}
"""


def header(brand, t):
    if brand == "eg":
        return (f'<div class="head"><div class="brand"><div class="logo">{BOLT.format(c="#0B0B0B")}</div>'
                f'<b>EletriGestor <span>PRO</span></b></div><div class="handle">@eletrigestor.pro</div></div>')
    return (f'<div class="head"><div class="brand"><div class="logo">{BOLT.format(c="#FFFFFF")}</div>'
            f'<div><b>MS <span>Manutenção</span></b><small>Instalações elétricas e wallbox · Luziânia-GO</small></div></div>'
            f'<div class="handle">(61) 98121-4135</div></div>')


def img(src):
    if os.path.exists(src):
        import base64, mimetypes
        m = mimetypes.guess_type(src)[0] or "image/jpeg"
        return "data:%s;base64,%s" % (m, base64.b64encode(open(src, "rb").read()).decode())
    return src


def body(s, i, n):
    k = s["kind"]
    if k == "cover":
        tag = f'<div class="tag">{fmt(s["tag"])}</div>' if s.get("tag") else ""
        ph = f'<img class="photo" style="height:470px" src="{img(s["photo"])}">' if s.get("photo") else ""
        return f'{ph}{tag}<h1>{fmt(s["title"])}</h1>' + (f'<div class="sub">{fmt(s["sub"])}</div>' if s.get("sub") else "")
    if k == "item":
        num = f'<div class="num">{s["n"]}</div>' if s.get("n") else ""
        return f'{num}<h2>{fmt(s["t"])}</h2><div class="desc">{fmt(s["d"])}</div>'
    if k == "stat":
        return f'<div class="big">{fmt(s["big"])}</div><h2>{fmt(s["t"])}</h2><div class="desc">{fmt(s["d"])}</div>'
    if k == "list":
        return f'<h2>{fmt(s["t"])}</h2><ul>' + "".join(f"<li>{fmt(x)}</li>" for x in s["items"]) + "</ul>"
    if k == "photo":
        return f'<img class="photo" src="{img(s["photo"])}"><h2>{fmt(s["t"])}</h2><div class="desc">{fmt(s["d"])}</div>'
    if k == "cta":
        b = f'<div class="btn">{fmt(s["btn"])}</div>' if s.get("btn") else ""
        sm = f'<div class="small">{fmt(s["small"])}</div>' if s.get("small") else ""
        return f'<h2 style="margin-top:0;font-size:78px">{fmt(s["t"])}</h2><div class="desc">{fmt(s["d"])}</div>{b}{sm}'
    raise ValueError(k)


def page(post, s, i, n, tt):
    t = THEMES[post["brand"]]
    H = 1920 if tt else 1350
    dots = "".join(f'<i class="{"on" if j == i else ""}"></i>' for j in range(n))
    swipe = '<div class="swipe">arrasta →</div>' if i < n - 1 else '<div class="swipe"></div>'
    return (f'<html><head><meta charset="utf-8"><style>{css(t, H, tt)}</style></head><body>'
            f'<div class="bar"></div>{header(post["brand"], t)}<div class="main">{body(s, i, n)}</div>'
            f'<div class="foot"><div class="dots">{dots}</div>{swipe}</div></body></html>')


def render(posts, out, out_tt=None, ids=None):
    os.makedirs(out, exist_ok=True)
    if out_tt:
        os.makedirs(out_tt, exist_ok=True)
    made = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for post in posts:
            if ids and post["id"] not in ids:
                continue
            n = len(post["slides"])
            variants = [(False, out, post["id"])]
            if post["brand"] == "eg" and out_tt:
                variants.append((True, out_tt, post["id_tt"]))
            for tt, d, pid in variants:
                pg = b.new_page(viewport={"width": 1080, "height": 1920 if tt else 1350})
                for i, s in enumerate(post["slides"]):
                    pg.set_content(page(post, s, i, n, tt), wait_until="networkidle")
                    f = os.path.join(d, f"{pid}_{i+1:02d}.jpg")
                    pg.screenshot(path=f, type="jpeg", quality=92)
                    made.append(f)
                pg.close()
        b.close()
    return made


if __name__ == "__main__":
    posts = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    out_tt = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("+") else None
    ids = [a[1:] for a in sys.argv[3:] if a.startswith("+")]
    for f in render(posts, out, out_tt, ids or None):
        print(f)
