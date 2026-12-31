# -*- coding: utf-8 -*-
"""由产品数据生成 /news/ 新品文章：每款一页 + 列表页 + sitemap 条目。

用法（仓库根目录）:
    python tools/build_news.py            # 生成/更新 news/*.html 与 news/index.html，并同步 sitemap.xml
    python tools/build_news.py --check    # 只统计，不写盘
每次上新品后跑一次；可重复运行（重写同名文件）。
"""
import os, io, re, sys, json, html, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD = os.path.join(ROOT, "products")
NEWS = os.path.join(ROOT, "news")
SITEMAP = os.path.join(ROOT, "sitemap.xml")
BASE = "https://www.skmeiglobal.com"
apply = "--check" not in sys.argv

CAT_NAME = {
    "digital-pu": "Digital Watch", "digital-silicone": "Digital Watch", "digital-stainless": "Digital Watch",
    "digital-leather": "Digital Watch", "digital-ss": "Digital Watch", "kids": "Kids Watch",
    "multi-function": "Multi-function Watch", "men-quartz": "Men's Quartz Watch", "women-quartz": "Women's Quartz Watch",
    "womens-quartz": "Women's Quartz Watch", "prayer": "Prayer Watch", "led": "LED Watch", "couple": "Couple Watch",
    "mechanical": "Mechanical Watch", "stainless": "Stainless Steel Watch", "dual-movement": "Dual-movement Watch",
}

def cat_name(cat):
    return CAT_NAME.get(cat.split("-")[0] if cat else "", "Watch") if not cat.startswith("multi-function") else "Multi-function Watch"

def esc(t):
    return html.escape(t, quote=True)

def page(slug, model, cat, img_main, about_html, specs_rows, colours, date_s):
    title = "%s %s - Specs, Colours and Wholesale" % (model, cat_name(cat))
    rows = "".join("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), esc(v)) for k, v in specs_rows)
    colour_txt = ", ".join(colours) if colours else "-"
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title}</title>
<meta name="description" content="{desc}" />
<link rel="canonical" href="{base}/news/{slug}.html" />
<meta property="og:type" content="article" />
<meta property="og:title" content="{title}" />
<meta property="og:image" content="{base}{img}" />
<style>
body{{font-family:system-ui,-apple-system,"Segoe UI",Arial,sans-serif;color:#1b2b3a;margin:0;background:#fff}}
.wrap{{max-width:860px;margin:0 auto;padding:28px 18px 60px}}
a{{color:#0f2a44}} h1{{font-size:30px;line-height:1.25;margin:10px 0 6px}} h2{{font-size:21px;margin:26px 0 10px}}
.crumb{{font-size:13px;color:#5c6f80}} .meta{{color:#5c6f80;font-size:14px;margin-bottom:16px}}
img.main{{width:100%;max-width:520px;border-radius:12px;display:block;margin:14px 0}}
table{{border-collapse:collapse;width:100%;margin:10px 0 4px}} th,td{{border:1px solid #dde5ec;padding:8px 10px;text-align:left;font-size:14px;vertical-align:top}} th{{width:34%;background:#f5f8fa;font-weight:600}}
.cta{{display:inline-block;margin-top:18px;background:#0f2a44;color:#fff;padding:11px 20px;border-radius:999px;text-decoration:none;font-weight:600}}
.cta:hover{{background:#1c4368}} .list a{{display:block;padding:10px 0;border-bottom:1px solid #e7edf4;text-decoration:none}}
</style>
</head>
<body>
<div class="wrap">
<p class="crumb"><a href="/">Home</a> / <a href="/news/">News</a> / {model}</p>
<h1>{h1}</h1>
<p class="meta">SKMEI Watch Factory &middot; {date}</p>
<img class="main" src="{img}" alt="{model} watch" width="520" height="520" loading="lazy" />
{about}
<h2>Specifications</h2>
<table>{rows}</table>
<p><strong>Colours:</strong> {colours}</p>
<p><a class="cta" href="/products/{slug}.html">View {model} details &amp; inquiry</a></p>
<p><a href="/news/">&larr; More new SKMEI models</a></p>
</div>
</body>
</html>
""".format(base=BASE, slug=slug, model=esc(model), title=esc(title), desc=esc(title), img=img_main, h1=esc(model + " " + cat_name(cat)), date=date_s, about=about_html, rows=rows, colours=esc(colour_txt))

def main():
    os.makedirs(NEWS, exist_ok=True)
    cards = []
    for f in sorted(os.listdir(PROD)):
        if not f.endswith(".html"):
            continue
        s = io.open(os.path.join(PROD, f), encoding="utf-8").read()
        m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        model = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else f[:-5]
        slug = f[:-5]
        cat = (re.search(r'images_webp/products/([^/"]+)/', s) or [None, ""])[1]
        imgs = re.findall(r'images_webp/products/[^"\']+?-\d\.webp', s)
        img = "/" + imgs[0] if imgs else ""
        about = ""
        am = re.search(r'<div class="pd-block" id="about-watch">(.*?)</div>', s, re.S)
        if am:
            about = re.sub(r"^\s*<h2[^>]*>.*?</h2>", "", am.group(1)).strip()
        rows = re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", s, re.S)
        specs = []
        for k, v in rows:
            k = re.sub(r"<[^>]+>", "", k).strip(); v = re.sub(r"<[^>]+>", "", v).strip()
            if k and v and k.lower() not in ("functions",):   # 只放短字段，长功能不塞
                specs.append((k, v))
        cols = re.findall(r'data-colour="([^"]+)"', s)
        date_s = "2026-12-30"
        html_out = page(slug, model, cat, img, about, specs, cols, date_s)
        if apply:
            io.open(os.path.join(NEWS, slug + ".html"), "w", encoding="utf-8").write(html_out)
        cards.append((slug, model, cat_name(cat)))

    # 列表页
    items = "".join('<a href="/news/%s.html">%s &middot; %s</a>\n' % (slug, esc(model), esc(cn)) for slug, model, cn in cards)
    idx = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>SKMEI News &amp; New Models</title>
<meta name="description" content="New SKMEI watch releases with specifications, colours and wholesale terms." />
<link rel="canonical" href="https://www.skmeiglobal.com/news/" />
<style>body{font-family:system-ui,Arial,sans-serif;color:#1b2b3a;margin:0}.wrap{max-width:860px;margin:0 auto;padding:28px 18px 60px}h1{font-size:30px;margin:10px 0 16px}a{color:#0f2a44;text-decoration:none}a:hover{text-decoration:underline}.list a{display:block;padding:10px 0;border-bottom:1px solid #e7edf4;font-size:15px}</style>
</head>
<body>
<div class="wrap">
<p class="crumb"><a href="/">Home</a> / News</p>
<h1>SKMEI News &amp; New Models</h1>
<div class="list">
%s
</div>
</div>
</body>
</html>
""" % items
    if apply:
        io.open(os.path.join(NEWS, "index.html"), "w", encoding="utf-8").write(idx)

    # sitemap：把 /news/ 与各篇文章加入（已存在的不重复）
    if apply and os.path.exists(SITEMAP):
        sm = io.open(SITEMAP, encoding="utf-8").read()
        add = []
        if BASE + "/news/" not in sm:
            add.append(BASE + "/news/")
        for slug, _m, _c in cards:
            u = BASE + "/news/" + slug + ".html"
            if u not in sm:
                add.append(u)
        if add:
            block = "".join("<url><loc>%s</loc><priority>0.6</priority></url>\n" % u for u in add)
            sm = sm.replace("</urlset>", block + "</urlset>")
            io.open(SITEMAP, "w", encoding="utf-8").write(sm)
        print("[news] sitemap +%d urls" % len(add))
    print("[news] %s %d articles -> %s" % ("wrote" if apply else "would write", len(cards), os.path.relpath(NEWS, ROOT)))


if __name__ == "__main__":
    main()
