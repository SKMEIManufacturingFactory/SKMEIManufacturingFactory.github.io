# -*- coding: utf-8 -*-
"""新品图片自动检查 / 自动修图（提亮、补成方形、过小检测）。

扫描 images_webp/products/ 下全部 .webp：
  - 不是正方形 → 白边补成方形（LIMIT 允许时）
  - 平均亮度 < 105（偏暗）→ 自动提亮 1.15 倍
  - 长边 < 800 px → 报「分辨率偏低」（不自动放大，避免糊图）
用法:
    python tools/image_qc.py            # 只检查，出报告
    python tools/image_qc.py --fix      # 自动提亮 / 补方形（先自动备份原图到 _image_backup/）
    python tools/image_qc.py --only new # 只检查新上传的（最近 30 分钟修改的文件）
依赖 Pillow。
"""
import os, io, sys, time
from PIL import Image, ImageEnhance, ImageStat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "images_webp", "products")
BACKUP = os.path.join(ROOT, "_image_backup")
fix = "--fix" in sys.argv
only_new = "--only" in sys.argv and "new" in sys.argv

DARK = 105
MIN_SIDE = 800


def backup(path):
    rel = os.path.relpath(path, BASE).replace(os.sep, "__")
    os.makedirs(BACKUP, exist_ok=True)
    dst = os.path.join(BACKUP, rel)
    if not os.path.exists(dst):
        io.open(dst, "wb").write(io.open(path, "rb").read())


def check(path):
    im = Image.open(path)
    w, h = im.size
    rgb = im.convert("RGB")
    mean = ImageStat.Stat(rgb).mean
    lum = 0.299 * mean[0] + 0.587 * mean[1] + 0.114 * mean[2]
    issues = []
    if w != h:
        issues.append("nonsquare")
    if min(w, h) < MIN_SIDE:
        issues.append("small")
    if lum < DARK:
        issues.append("dark")
    return im, w, h, round(lum), issues


def main():
    now = time.time()
    total = 0; flagged = []; fixed = 0
    for r, ds, fs in os.walk(BASE):
        for fn in fs:
            if not fn.lower().endswith(".webp"):
                continue
            p = os.path.join(r, fn)
            if only_new and now - os.path.getmtime(p) > 1800:
                continue
            total += 1
            try:
                im, w, h, lum, issues = check(p)
            except Exception as e:
                flagged.append((p, ["error:" + str(e)[:30]])); continue
            if not issues:
                continue
            flagged.append((os.path.relpath(p, ROOT), issues, "%dx%d L%d" % (w, h, lum)))
            if fix and ("dark" in issues or "nonsquare" in issues):
                backup(p)
                rgb = Image.open(p).convert("RGB")
                if "nonsquare" in issues:
                    side = max(w, h)
                    sq = Image.new("RGB", (side, side), (255, 255, 255))
                    sq.paste(rgb, ((side - w) // 2, (side - h) // 2))
                    rgb = sq
                if "dark" in issues:
                    rgb = ImageEnhance.Brightness(rgb).enhance(1.15)
                rgb.save(p, "WEBP", quality=82, method=6)
                fixed += 1
    print("[image-qc] scanned %d, flagged %d, fixed %d" % (total, len(flagged), fixed))
    for x in flagged[:20]:
        print("  ", x)


if __name__ == "__main__":
    main()
