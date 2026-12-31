# -*- coding: utf-8 -*-
"""上新品后的一键后处理：相关款式 → 色卡坐标检测 → 图片体检。

用法（仓库根目录）:
    python tools/post_build.py                # 全套（写 related / colour_tiles，图片只体检）
    python tools/post_build.py --fix-images    # 图片同时自动修（提亮 / 补方形）
每条也可以单独跑：tools/build_related.py --apply / tools/build_colour_tiles.py --apply / tools/image_qc.py --fix
"""
import os, sys, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, "tools")


def run(script, *args):
    cmd = [sys.executable, os.path.join(T, script)] + list(args)
    print("\n>>>", script, " ".join(args))
    subprocess.check_call(cmd)


def main():
    run("build_related.py", "--apply")
    run("build_colour_tiles.py", "--apply")
    run("build_news.py")
    run("build_detail_pages.py", "--check")
    if "--fix-images" in sys.argv:
        run("image_qc.py", "--fix")
    else:
        run("image_qc.py")


if __name__ == "__main__":
    main()
