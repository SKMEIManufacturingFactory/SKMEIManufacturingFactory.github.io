# -*- coding: utf-8 -*-
"""给所有产品详情页生成 / 重建「Related SKMEI models」相关款式区块。

用法（在仓库根目录执行）:
    python tools/build_related.py            # 只统计
    python tools/build_related.py --apply    # 写入 products/*.html

规则：同分类相邻 20 款（按文件名数字排序，循环取，排除自己）；分类不足 20 款时从同前缀兄弟分类补足，仍不足则全站补足。每页卡片数由 RELATED_N 控制。
每次上新品或改分类后跑一次即可；幂等（先删旧块再重建）。
"""
import os, io, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "products")
apply = "--apply" in sys.argv
RELATED_N = 20  # 每页相关款式数量（4 列网格，建议 16/20/24）


def scan():
    items = {}
    for f in os.listdir(D):
        if not f.endswith(".html"):
            continue
        s = io.open(os.path.join(D, f), encoding="utf-8").read()
        m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        model = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else f[:-5]
        mi = re.search(r'images_webp/products/([^/"]+)/(\d+-1)\.webp', s)
        if mi:
            cat, img = mi.group(1), "/images_webp/products/%s/%s.webp" % (mi.group(1), mi.group(2))
        else:
            cat, img = "", ""
        items[f] = {"model": model, "cat": cat, "img": img}
    return items


def num(fn):
    m = re.search(r"(\d+)", fn)
    return int(m.group(1)) if m else 0


STYLE = ('<style>.pd-related .rel-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}'
         '.pd-related .rel-grid a{display:block;text-decoration:none;color:inherit}'
         '.pd-related .rel-grid img{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:10px;display:block;background:#f3f5f7}'
         '.pd-related .rel-grid .rel-name{font-size:13px;font-weight:600;padding:7px 2px 0}'
         '@media(max-width:640px){.pd-related .rel-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}'
         '</style>\n')


def block(items, nbrs):
    cards = []
    for nf in nbrs:
        it = items[nf]
        cards.append(
            '<a href="%s"><img src="%s" alt="%s" width="300" height="300" loading="lazy" /><span class="rel-name">%s</span></a>'
            % (nf, it["img"], it["model"], it["model"])
        )
    return ('\n        <section class="pd-related" aria-label="Related SKMEI models" style="max-width:1100px;margin:34px auto 10px;padding:0 18px">\n'
            '            ' + STYLE +
            '            <h2 style="font-size:22px;margin:0 0 14px">Related SKMEI models</h2>\n'
            '            <div class="rel-grid">\n'
            '                ' + "\n                ".join(cards) + '\n'
            '            </div>\n'
            '        </section>\n')


def run():
    items = scan()
    groups = {}
    for f, it in items.items():
        groups.setdefault(it["cat"], []).append(f)
    for c in groups:
        groups[c].sort(key=lambda fn: (num(fn), fn))

    done = 0
    for f, it in items.items():
        g = groups[it["cat"]]
        idx = g.index(f)
        others = g[idx + 1:] + g[:idx]
        if len(others) < RELATED_N:
            pre = it["cat"].split("-")[0]
            for c2, g2 in groups.items():
                if c2 != it["cat"] and c2.startswith(pre):
                    for x in g2:
                        if x != f and x not in others:
                            others.append(x)
        if len(others) < RELATED_N:
            for x in items:
                if x != f and x not in others:
                    others.append(x)
                if len(others) >= RELATED_N:
                    break
        picks = others[:RELATED_N]
        if not picks:
            continue
        p = os.path.join(D, f)
        s = io.open(p, encoding="utf-8", newline="").read()
        s = re.sub(r'\n?[ \t]*<section class="pd-related".*?</section>\n?', '\n', s, flags=re.S)
        k = s.rfind("    </main>")
        if k < 0:
            k = s.rfind("</main>")
        if k < 0:
            continue
        s2 = s[:k].rstrip("\n") + "\n" + block(items, picks) + s[k:]
        if apply and s2 != s:
            io.open(p, "w", encoding="utf-8", newline="").write(s2)
        done += 1
    print("[related] %s pages, %d categories" % (done, len(groups)))


if __name__ == "__main__":
    run()
