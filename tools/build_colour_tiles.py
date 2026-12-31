# -*- coding: utf-8 -*-
"""色卡「齐色图」颜色格自动检测：把每款第 2 张图（色卡）切成颜色格坐标，
结果写入 assets/colour_tiles.json，供产品页「点颜色 → 显示该颜色小图 / 高亮」使用。

用法:
    python tools/build_colour_tiles.py            # 只检测并打印统计
    python tools/build_colour_tiles.py --apply    # 写入 assets/colour_tiles.json

自动检测失败（格数与颜色按钮数不一致）的款记为 "auto": false，前端自动回退为整张色卡。
每次上新品后跑一次；依赖 numpy、opencv-python（pip install numpy opencv-python）。
"""
import os, io, sys, re, json
import numpy as np

try:
    import cv2
except Exception:
    cv2 = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD = os.path.join(ROOT, "products")
OUT = os.path.join(ROOT, "assets", "colour_tiles.json")
apply = "--apply" in sys.argv


def _bands(v, min_gap=6, thr=0.004):
    if v.max() <= 0:
        return []
    on = v > v.max() * thr
    idx = np.where(on)[0]
    if len(idx) == 0:
        return []
    out = []; s = p = idx[0]
    for i in idx[1:]:
        if i - p > min_gap:
            out.append((s, p)); s = i
        p = i
    out.append((s, p))
    return out


def detect(path, n):
    """返回 [(x,y,w,h)...]（1200 空间像素），不确定则 []。"""
    if cv2 is None:
        return []
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return []
    h, w = img.shape
    ink = (img < 240).astype(np.uint8)

    # 去掉顶部页眉区（找上部第一个 >=15 行宽空白带之后）
    rows = ink.sum(1); blank = rows < w * 0.004; run = 0; start = None
    for i in range(h):
        if blank[i]:
            run += 1
        else:
            if run >= 15 and start is None and i > h * 0.10:
                start = i - run // 2
            run = 0
    if start is None:
        start = int(h * 0.18)

    # 方案 A：投影切行切列
    rects = []
    rb = [(a + start, b + start) for a, b in _bands(ink[start:].sum(1), 6, 0.004) if (b - a) >= h * 0.14]
    for a, b in rb:
        up = ink[a:a + int((b - a) * 0.72)]
        for x1, x2 in _bands(up.sum(0), 8, 0.004):
            if (x2 - x1) >= w * 0.08:
                rects.append([int(x1), int(a), int(x2 - x1), int(b - a)])
    if len(rects) == n:
        return rects

    # 方案 B：连通域
    nlab, lab, stats, cent = cv2.connectedComponentsWithStats((ink * 255), 8)
    cc = []
    for i in range(1, nlab):
        x, y, ww, hh, area = stats[i]
        if ww < w * 0.10 or hh < h * 0.18:
            continue
        if ww > w * 0.9 and hh < h * 0.28:
            continue
        cc.append([int(x), int(y), int(ww), int(hh)])
    cc.sort(key=lambda r: (r[1] // 60, r[0]))
    if len(cc) == n:
        return cc
    return []


# 点颜色不做预览/放大的型号（无可用的逐色色卡）
NO_PREVIEW = {"skmei-0926", "skmei-1179"}


def main():
    res = {}
    ok = miss = 0
    for f in sorted(os.listdir(PROD)):
        if not f.endswith(".html"):
            continue
        s = io.open(os.path.join(PROD, f), encoding="utf-8").read()
        cols = re.findall(r'data-colour="([^"]+)"', s)
        if not cols:
            continue
        # 色卡不一定在第 2 张（有的款第 2 张是细节拼图）：对 1–4 槽逐张检测，取格数与颜色按钮数一致的槽
        found = re.findall(r'images_webp/products/([^/"]+)/(\d+)-(\d)\.webp', s)
        seen = []
        for c, n, k in found:
            key = (c, n, k)
            if key not in seen:
                seen.append(key)
        rects = []; card = ""
        for c, n, k in seen:
            if k == "1":
                continue
            p = os.path.join(ROOT, "images_webp", "products", c, "%s-%s.webp" % (n, k))
            if not os.path.exists(p):
                continue
            r = detect(p, len(cols))
            if len(r) != len(cols):
                continue
            if k == "2":
                # 第 2 张是最常见的色卡位置：命中即用
                rects = r; card = "/images_webp/products/%s/%s-%s.webp" % (c, n, k); break
            try:
                im = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
                wh = float((im > 245).mean())
            except Exception:
                wh = 0.0
            # 第 3/4 张必须是白底（色卡），避免把白底参数表/细节拼图误当色卡
            if wh >= 0.55:
                rects = r; card = "/images_webp/products/%s/%s-%s.webp" % (c, n, k); break
        if not card and seen:
            c, n, k = seen[1] if len(seen) > 1 else seen[0]
            card = "/images_webp/products/%s/%s-%s.webp" % (c, n, k)
        slug = f[:-5]
        if slug in NO_PREVIEW:
            # 这些款没有可用的逐色色卡，点颜色不做图片预览/放大
            res[slug] = {"card": card, "auto": False, "no_preview": True, "tiles": [], "n": len(cols)}
            continue
        res[slug] = {"card": card, "auto": len(rects) == len(cols), "tiles": rects, "n": len(cols)}
        if rects:
            ok += 1
        else:
            miss += 1
    print("[colour-tiles] detected %d / %d (fallback to full card: %d)" % (ok, ok + miss, miss))
    if apply:
        json.dump(res, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("[colour-tiles] wrote", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
