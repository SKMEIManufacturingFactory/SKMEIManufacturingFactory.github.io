# -*- coding: utf-8 -*-
"""v32：按 assets/products.json 校验 / 生成新品详情页

用法：
    python tools/build_detail_pages.py               # 本地：补齐缺失或过期的详情页 + sitemap + products.html
    python tools/build_detail_pages.py --check       # 只校验，不写仓库文件；待生成的页面放进 --out 目录（CI 默认）
    python tools/build_detail_pages.py --check --out _out
    python tools/build_detail_pages.py --model 9432  # 只处理一个型号（调试）

处理哪些记录：
    products.json 里带 specs 的记录（2026-12 起的新格式记录）；老记录没有 specs，原样跳过、不报错。

生成规则（复用 add_product.py 与 tools/_detail_template.html，和本地跑 add_product 的结果一字不差）：
    - 标题 / meta / JSON-LD / 规格表 / 颜色按钮 由图集、type、title、specs、colours 自动填
    - 版式 v27：主图 = images[0]，缩略图 = images[1:]
    - 定制起订量按 Case material 自动写：合金壳 100 pcs 每色 + 合金壳颜色任选一种；非合金 200 pcs 每色；批发 20 pcs 起

校验项（--check 和写盘前都会做）：
    - model / cat / added(YYYY-MM-DD) / type 必填，cat 必须在 _categories 里
    - images 至少 1 张（不限定张数，按你实际上传的图来），路径在 images_webp/products/ 下、.webp 结尾、文件真实存在、
      方形、边长不超过 1200px（装了 Pillow 才查尺寸）；第一张是主图，其余是缩略图
    - specs 必须正好 9 行、键名与顺序固定：Movement / Case material / Case size / Total length /
      Watch window / Strap / Weight / Water resistance / Functions，值不能为空
    - colours 至少 1 个，不能重复
    - slug 不能和其它型号重复

退出码：数据有错 -> 1；只有“待生成”-> 0（--check 模式下待生成不算错）
"""
import argparse
import datetime
import glob
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True  # 不在 tools/ 里留 __pycache__
import add_product as A  # noqa: E402

SPEC_KEYS = ['Movement', 'Case material', 'Case size', 'Total length', 'Watch window',
             'Strap', 'Weight', 'Water resistance', 'Functions']
MIN_IMAGES = 1       # 不限定张数：1 张主图也行，多传几张就多几张缩略图
IMG_MAX = 1200       # 边长上限（方形图，建议 1200x1200）


def read_text(path):
    with io.open(path, encoding='utf-8', newline='') as fh:
        return fh.read()


def load_json(path):
    with io.open(path, encoding='utf-8') as fh:
        return json.load(fh)


def set_root(root):
    """把 add_product 的路径指到指定仓库根（测试用；正常就是本文件上一级）。"""
    A.ROOT = root
    A.DATA = os.path.join(root, 'assets', 'products.json')
    A.TPL = os.path.join(root, 'tools', '_detail_template.html')


def check_images(rec, root, model):
    errs = []
    imgs = rec.get('images') or []
    if len(imgs) < MIN_IMAGES:
        errs.append('%s: images 至少要 %d 张（第一张是主图）' % (model, MIN_IMAGES))
    try:
        from PIL import Image
    except Exception:
        Image = None
    for i, im in enumerate(imgs, 1):
        if not isinstance(im, str) or not im.startswith('images_webp/products/'):
            errs.append('%s: 第 %d 张图路径要在 images_webp/products/ 下：%r' % (model, i, im))
            continue
        if not im.lower().endswith('.webp'):
            errs.append('%s: 第 %d 张图要是压缩后的 .webp：%s' % (model, i, im))
            continue
        fp = os.path.join(root, im.replace('/', os.sep))
        if not os.path.exists(fp):
            errs.append('%s: 第 %d 张图文件不存在：%s' % (model, i, im))
            continue
        if Image is not None:
            try:
                with Image.open(fp) as im_obj:
                    w, h = im_obj.size
                if w != h:
                    errs.append('%s: 第 %d 张图不是方图（%dx%d），列表卡片是方形裁切，请用 1:1 的图：%s' % (model, i, w, h, im))
                elif w > IMG_MAX:
                    errs.append('%s: 第 %d 张图是 %dx%d，边长超过 %d，请压缩后再传：%s' % (model, i, w, h, IMG_MAX, im))
            except Exception as e:
                errs.append('%s: 第 %d 张图打不开（%s）：%s' % (model, i, str(e)[:60], im))
    return errs


def check_record(rec, data, root, seen_slugs):
    """返回 (errors, slug)。只对带 specs 的新格式记录做检查。"""
    errs = []
    model = (rec.get('model') or '').strip()
    slug = A.slug_for(model, rec.get('slug')) if model else ''
    if not model:
        return ['有一条记录缺 model'], ''
    cat = rec.get('cat')
    if cat not in data.get('_categories', []):
        errs.append('%s: cat 不在 _categories 里：%r' % (model, cat))
    added = rec.get('added') or ''
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', added):
        errs.append('%s: added 要写 YYYY-MM-DD，现在是 %r' % (model, added))
    else:
        try:
            datetime.date.fromisoformat(added)
        except ValueError:
            errs.append('%s: added 不是有效日期：%r' % (model, added))
    if not (rec.get('type') or '').strip():
        errs.append('%s: 缺 type（例如 "Quartz watch"）' % model)
    errs += check_images(rec, root, model)
    specs = rec.get('specs')
    if not isinstance(specs, list) or not specs:
        errs.append('%s: 缺 specs（9 行规格）' % model)
    else:
        bad = [s for s in specs if not (isinstance(s, (list, tuple)) and len(s) == 2)]
        if bad:
            errs.append('%s: specs 每行要是 ["键", "值"] 两元素：%r' % (model, bad[0]))
        else:
            keys = [s[0] for s in specs]
            if keys != SPEC_KEYS:
                errs.append('%s: specs 的键名或顺序不对，应为 %s，现在是 %s' % (model, ' / '.join(SPEC_KEYS), ' / '.join(map(str, keys))))
            for k, v in specs:
                if not str(v).strip():
                    errs.append('%s: specs 里 %s 的值为空' % (model, k))
    cols = rec.get('colours')
    if not isinstance(cols, list) or not cols:
        errs.append('%s: 缺 colours（颜色名数组）' % model)
    else:
        seen = set()
        for c in cols:
            if not str(c).strip():
                errs.append('%s: colours 里有空值' % model)
            elif str(c).strip().lower() in seen:
                errs.append('%s: colours 里重复了：%s' % (model, c))
            else:
                seen.add(str(c).strip().lower())
    if slug and slug in seen_slugs:
        errs.append('%s: slug 和其它型号撞了：%s' % (model, slug))
    return errs, slug


def phtml_pending(pairs, root):
    """检查 products.html 源码里 DETAIL_SLUGS / customNameMap 还缺哪些（只读）。"""
    f = os.path.join(root, 'products.html')
    s = read_text(f)
    ds = s.split('window.DETAIL_SLUGS', 1)[-1].split('};', 1)[0]
    miss_slug, miss_name = [], []
    for model, cat, slug in pairs:
        if ('"%s":' % model) not in ds:
            miss_slug.append(model)
        a = "'%s': [" % cat
        pos = s.find(a)
        if pos < 0:
            miss_name.append(model)
            continue
        end = s.find(']', pos)
        if ("'%s'" % model) not in s[pos:end]:
            miss_name.append(model)
    return miss_slug, miss_name


def sitemap_pending(pairs, root):
    s = read_text(os.path.join(root, 'sitemap.xml'))
    out = []
    for model, slug, added in pairs:
        loc = A.SITE + '/products/' + slug + '.html'
        if loc not in s:
            out.append(model)
    return out


def run(args):
    root = os.path.abspath(args.root or os.path.dirname(HERE))
    set_root(root)
    data_path = args.data or os.path.join(root, 'assets', 'products.json')
    data = load_json(data_path)
    out_dir = args.out if (args.out and not os.path.isabs(args.out)) else (args.out or os.path.join(root, '_build'))
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(os.getcwd(), out_dir)
    only = args.model.strip().lower() if args.model else None

    errors, pending, unchanged, skipped = [], [], [], 0
    n_new = 0
    seen_slugs = {}
    pairs = []
    to_write = []

    for idx, rec in enumerate(data.get('products', [])):
        model = (rec.get('model') or '').strip()
        if only and only not in model.lower():
            continue
        if not rec.get('specs'):
            skipped += 1  # 老格式记录（无 specs）不处理
            continue
        n_new += 1
        errs, slug = check_record(rec, data, root, seen_slugs)
        seen_slugs[slug] = model
        if errs:
            errors += errs
            continue
        pairs.append((model, rec['cat'], slug))
        try:
            slug2, html = A.build_detail(dict(rec), {k: v for k, v in rec['specs']}, rec['images'])
        except Exception as e:  # 模板/数据异常都归为错误，不让半截页面落盘
            errors.append('%s: 生成详情页失败：%s' % (model, str(e)[:120]))
            continue
        path = os.path.join(root, 'products', slug2 + '.html')
        new_txt = html.replace('\r\n', '\n')
        if not os.path.exists(path):
            state = 'missing'
        else:
            old_txt = read_text(path).replace('\r\n', '\n')
            state = 'ok' if old_txt == new_txt else 'stale'
        if state == 'ok':
            unchanged.append(model)
        else:
            pending.append({'model': model, 'slug': slug2, 'state': state})
            to_write.append((path, html, state, model))

    sitemap_miss = sitemap_pending([(m, s, '') for m, c, s in pairs], root) if pairs else []
    phtml_slug_miss, phtml_name_miss = phtml_pending(pairs, root) if pairs else ([], [])

    # ---- 输出 ----
    def emit(line=''):
        sys.stdout.write(line + '\n')

    emit('== build_detail_pages ==')
    emit('仓库: %s' % root)
    emit('模式: %s' % ('--check 只校验（不写仓库文件）' if args.check else '写入'))
    emit('新格式记录（带 specs）: %d 条 | 跳过老格式: %d 条' % (n_new, skipped))
    emit('数据错误: %d' % len(errors))
    for e in errors:
        emit('  [错误] ' + e)
    emit('详情页待生成: %d（缺失 %d / 过期 %d）'
         % (len(pending), sum(1 for x in pending if x['state'] == 'missing'), sum(1 for x in pending if x['state'] == 'stale')))
    for x in pending:
        emit('  [待生成] %s -> products/%s.html（%s）' % (x['model'], x['slug'], '还没有这个文件' if x['state'] == 'missing' else '记录改过，页面要重建'))
    emit('详情页已最新: %d' % len(unchanged))
    emit('sitemap.xml 待补: %d %s' % (len(sitemap_miss), sitemap_miss or ''))
    emit('products.html 待补: DETAIL_SLUGS %d %s | customNameMap %d %s'
         % (len(phtml_slug_miss), phtml_slug_miss or '', len(phtml_name_miss), phtml_name_miss or ''))

    def nl_of(html):
        # 跟仓库现有详情页保持同一种换行（模板是什么就用什么）
        tpl = read_text(A.TPL)
        return '\r\n' if '\r\n' in tpl else '\n'

    if args.check:
        for path, html, state, model in to_write:
            dn = os.path.join(out_dir, 'products')
            os.makedirs(dn, exist_ok=True)
            if nl_of(html) == '\r\n':
                html = html.replace('\r\n', '\n').replace('\n', '\r\n')
            with io.open(os.path.join(dn, os.path.basename(path)), 'w', encoding='utf-8', newline='') as fh:
                fh.write(html)
        if to_write or sitemap_miss or phtml_slug_miss:
            os.makedirs(out_dir, exist_ok=True)
            manifest = {'pending': pending, 'sitemap_missing': sitemap_miss,
                        'phtml_missing_slug': phtml_slug_miss, 'phtml_missing_name': phtml_name_miss,
                        'errors': errors}
            with io.open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8') as fh:
                json.dump(manifest, fh, ensure_ascii=False, indent=1)
            emit('待生成页面已放进: %s' % out_dir)
    else:
        if errors:
            emit('有数据错误，整批不写盘。修好上面的 [错误] 再跑一次。')
            return 1
        for path, html, state, model in to_write:
            if nl_of(html) == '\r\n':
                html = html.replace('\r\n', '\n').replace('\n', '\r\n')
            with io.open(path, 'w', encoding='utf-8', newline='') as fh:
                fh.write(html)
            emit('  写入 products/%s（%s）' % (os.path.basename(path), '新建' if state == 'missing' else '重建'))
        # sitemap 用该记录自己的 added 日期补
        by_slug = {}
        for rec in data.get('products', []):
            if rec.get('specs'):
                by_slug[A.slug_for(rec['model'], rec.get('slug'))] = rec.get('added') or ''
        for model, cat, slug in pairs:
            if slug in by_slug:
                r = A.add_sitemap(slug, by_slug[slug])
                if r.endswith('added'):
                    emit('  sitemap.xml 补: products/%s.html' % slug)
        a_slug, a_name = A.sync_products_html(list(reversed(pairs)))
        if a_slug or a_name:
            emit('  products.html 补: DETAIL_SLUGS %s | customNameMap %s' % (a_slug, a_name))
        emit('已写入。本地可起预览确认，然后 commit/push。')

    # ---- GitHub Step Summary ----
    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if summ:
        lines = ['## 产品详情页校验', '',
                 '| 项目 | 结果 |', '|---|---|',
                 '| 新格式记录 | %d |' % n_new,
                 '| 数据错误 | %d |' % len(errors),
                 '| 详情页待生成 | %d（缺失 %d / 过期 %d） |' % (len(pending), sum(1 for x in pending if x['state'] == 'missing'), sum(1 for x in pending if x['state'] == 'stale')),
                 '| sitemap 待补 | %d |' % len(sitemap_miss),
                 '| products.html 待补 | DETAIL_SLUGS %d / customNameMap %d |' % (len(phtml_slug_miss), len(phtml_name_miss)),
                 '']
        if errors:
            lines += ['### 数据错误（要改 products.json）', ''] + ['- ' + e for e in errors] + ['']
        if pending:
            lines += ['### 待生成详情页', ''] + ['- %s -> products/%s.html（%s）' % (x['model'], x['slug'], '缺失' if x['state'] == 'missing' else '过期') for x in pending] + ['']
        if sitemap_miss:
            lines += ['### sitemap.xml 缺这些型号', ''] + ['- ' + m for m in sitemap_miss] + ['']
        if phtml_slug_miss or phtml_name_miss:
            lines += ['### products.html 源码缺这些型号', '', '- DETAIL_SLUGS: %s' % (', '.join(phtml_slug_miss) or '无'), '- customNameMap: %s' % (', '.join(phtml_name_miss) or '无'), '']
        if not errors and not pending and not sitemap_miss and not phtml_slug_miss and not phtml_name_miss:
            lines += ['全部通过，无需生成。', '']
        with io.open(summ, 'a', encoding='utf-8') as fh:
            fh.write('\n'.join(lines) + '\n')

    return 1 if errors else 0


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument('--check', action='store_true', help='只校验：不写仓库文件，待生成页面放进 --out 目录')
    ap.add_argument('--out', default='', help='--check 时待生成页面输出目录（默认 <仓库>/_build）')
    ap.add_argument('--root', default='', help='仓库根目录（默认本脚本的上一级）')
    ap.add_argument('--data', default='', help='products.json 路径（默认 <仓库>/assets/products.json）')
    ap.add_argument('--model', default='', help='只处理包含这个字符串的型号')
    args = ap.parse_args()
    raise SystemExit(run(args))


if __name__ == '__main__':
    main()
