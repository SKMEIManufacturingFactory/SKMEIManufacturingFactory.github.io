# -*- coding: utf-8 -*-
"""给所有产品详情页生成 / 重建「Related SKMEI models」相关款式区块。

用法（在仓库根目录执行）:
    python tools/build_related.py            # 只统计
    python tools/build_related.py --apply    # 写入 products/*.html

规则：只在大类家族内推荐（盒子只出盒子；男士石英只出男士石英，可跨钢带/皮带/硅胶/PU/尼龙；女士石英同理；数显、双机芯、多功能各成一族；不锈钢/电子/机械/儿童/情侣/盒子各自独立）。族内按子类顺序轮流取（当前子类取本款之后的款，其余子类从第一张起），轮完再回头继续，取满 RELATED_N 款或族内全部取完即止；永远排除本款，绝不跨族补足，不做重复。每页卡片数由 RELATED_N 控制。
每次上新品或改分类后跑一次即可；幂等（先删旧块再重建）。
"""
import os, io, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "products")
apply = "--apply" in sys.argv
RELATED_N = 20  # 每页相关款式数量（4 列网格，建议 16/20/24）


def family(cat):
    """返回大类家族 key：只在同族内推荐，不跨大类。"""
    p = cat.split("-")
    if len(p) >= 2 and p[0] in ("men", "women"):
        return p[0] + "-" + p[1]
    for pre in ("digital", "dual-movement", "multi-function"):
        if cat.startswith(pre + "-"):
            return pre
    return cat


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


# 各大类内部子类的推荐轮转顺序（未列出的子类按名称排在后面）
FAM_ORDER = {
    "men-quartz": ["ss", "leather", "silicone", "pu", "nylon"],
    "women-quartz": ["ss", "leather", "silicone", "pu"],
    "digital": ["ss", "pu", "silicone", "leather"],
    "dual-movement": ["ss", "pu", "silicone", "leather"],
    "multi-function": ["solar", "compass", "barometer", "thermometer", "pedometer"],
}


def cat_order(fam, cats):
    """返回某个大类下子类的轮转顺序。"""
    pref = FAM_ORDER.get(fam, [])
    known = [c for c in pref if c in cats]
    rest = sorted(c for c in cats if c not in pref)
    return known + rest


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
        it["fam"] = family(it["cat"])
        groups.setdefault(it["cat"], []).append(f)
    for c in groups:
        groups[c].sort(key=lambda fn: (num(fn), fn))

    fams = {}  # family -> {cat: [files]}
    for c, g in groups.items():
        fams[family(c)] = {it2: g2 for it2, g2 in groups.items() if family(it2) == family(c)}

    done = 0
    short = []
    for f, it in items.items():
        fam = it["fam"]
        by_cat = fams[fam]
        cats = cat_order(fam, by_cat.keys())
        cur = it["cat"]
        if cur in cats:
            cats = [cur] + [c for c in cats if c != cur]
        # 当前子类：只取本款之后的款（循环回本款即停，所以不含本款）；其余子类：从第一张起
        queues = {}
        for c in cats:
            lst = by_cat[c]
            if c == cur:
                i = lst.index(f)
                queues[c] = lst[i + 1:] + lst[:i]
            else:
                queues[c] = list(lst)
        picks = []
        while len(picks) < RELATED_N and any(queues[c] for c in cats):
            for c in cats:
                if not queues[c]:
                    continue
                picks.append(queues[c].pop(0))
                if len(picks) >= RELATED_N:
                    break
        if not picks:
            continue
        if len(picks) < RELATED_N:
            short.append((fam, len(picks)))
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
    print("[related] %s pages, %d families" % (done, len(fams)))
    agg = {}
    for fam, n in short:
        agg[fam] = n
    for fam in sorted(agg):
        print("  exhausted family: %s -> all %d other models shown" % (fam, agg[fam]))


if __name__ == "__main__":
    run()
