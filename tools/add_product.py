# -*- coding: utf-8 -*-
"""SKMEI 官网：新增产品（写 products.json + 生成详情页 + 补 sitemap）

用法：
    python tools/add_product.py 新品.json        # 单个新品
    python tools/add_product.py 新品.json --dry  # 只看会改什么，不写盘
    python tools/add_product.py 一批.json        # 批量：文件里是 [ {...}, {...} ] 数组
    python tools/add_product.py a.json b.json    # 批量：多个文件，按命令行顺序
    python tools/add_product.py 一批.json --dry  # 批量只检查不写盘

批量规则：
    - 所有条目的 model 不能重复、不能已在 products.json 里，slug 不能撞已有详情页；
      有任何一条不合格，整批都不写（会列出全部问题）。
    - 每一条都会生成自己的 products/<slug>.html，并在 sitemap.xml 补一行。
    - 同一天(added 相同)的产品在列表里的先后 = 在数组里的先后：排前面的显示在前面。
      以后想调整同一天的顺序，直接改 products.json 里这些条目的先后即可。
    - 每条仍需要自己的 model / cat / images（+ type / specs / colours 等），
      只是全部写在同一个 JSON 里，一次命令处理完。
    - 定制起订量按 specs 里的 Case material 自动写：合金壳（Zinc alloy / Aluminum alloy）100 pcs 每色起，
      PC / ABS 等 200 pcs 每色起；要改就自己填 desc。
    - v31：写盘时会顺便把新品补进 products.html 源码的两处写死数据（window.DETAIL_SLUGS 的
      「型号→详情页文件名」、customNameMap 对应子分类数组头部），已存在则跳过，无需手工改写。

新品.json 字段（除 model / cat / images 外都可省）：
{
  "model": "SKMEI 2666",                       // 型号，列表和详情页都用它
  "cat":   "digital-pu",                       // 放到哪个子分类（文件名 = images_webp/products/ 下的文件夹名）
  "added": "2026-12-20",                       // 上架日 YYYY-MM-DD；列表按它倒序，越新越上面
  "images": ["images_webp/products/digital-pu/38-1.webp", "...-2.webp"],   // 第一张是主图
  "type": "Digital watch",                     // 用在副标题 / meta 里
  "specs": [["Movement","Digital"], ["Case material","ABS"], ["Watch window","Resin"], ["Strap","Silicone"], ["Water resistance","5 ATM"], ["Functions","..."]],
  "colours": ["Black","Blue"],                 // 颜色名
  "desc": "...",                               // 可选：meta description，不写就按 specs 自动拼
  "material": "...",                           // 可选：结构化数据里的材质，不写就按 Case material / Strap / Watch window 自动拼
  "title": "...",                              // 可选：<title>，不写自动拼
  "slug": "skmei-2666"                         // 可选：详情页文件名，不写就按型号生成
}

做完之后：本地预览确认 → 自己 push 或让 Agent push。
"""
import io
import os
import re
import sys
import json
import shutil
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'assets', 'products.json')
TPL = os.path.join(ROOT, 'tools', '_detail_template.html')
SITE = 'https://www.skmeiglobal.com'


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def slug_for(model, given=None):
    if given:
        return given
    tail = model.replace('SKMEI', '').strip().lower()
    tail = re.sub(r'[^a-z0-9]+', '-', tail).strip('-')
    return 'skmei-' + tail


def build_desc(p, spec):
    if p.get('desc'):
        return p['desc']
    case = spec.get('Case material', '')
    win = spec.get('Watch window', '')
    strap = spec.get('Strap', '').split(',')[0].strip().split(',')[0].strip()
    wr = spec.get('Water resistance', '')
    # 参数图没写的项（写作 Not specified）不进 meta description，避免出现 "Not specified window" 这类句子
    _skip = ('not specified', 'n/a', '-', 'none')
    case = '' if case.strip().lower() in _skip else case
    win = '' if win.strip().lower() in _skip else win
    strap = '' if strap.strip().lower() in _skip else strap
    wr = '' if wr.strip().lower() in _skip else wr
    cols = len(p.get('colours') or [])
    bits = []
    if case:
        bits.append('%s case' % case)
    if win:
        bits.append('%s window' % win)
    if strap:
        bits.append('%s strap' % strap)
    if wr:
        bits.append('%s water resistant' % wr)
    # 颜色 / 起订这些数字按站点现行规则写：批发 20 pcs；
    # 定制按表壳材质区分：合金壳（Zinc alloy / Aluminum alloy）100 pcs 每色起，PC / ABS 等 200 pcs 每色起
    lc = (case or '').lower()
    if 'alloy' in lc:
        custom_rule = 'customisation from 100 pcs per colour'
    elif case:
        custom_rule = 'customisation from 200 pcs per colour'
    else:
        custom_rule = 'customisation quoted per requirement'
    if (p.get('cat') or '') == 'led':
        tail = 'Wholesale from 20 pcs.'
    else:
        tail = 'Wholesale from 20 pcs, %s.' % custom_rule
    if cols:
        tail = '%d colours. %s' % (cols, tail)
    head = '%s %s' % (p['model'], p.get('type', '').strip() or 'watch')
    return ': '.join([head, ', '.join(bits)]) + '. ' + tail


def build_material(p, spec):
    if p.get('material'):
        return p['material']
    bits = []
    if spec.get('Case material'):
        bits.append('%s case' % spec['Case material'])
    if spec.get('Strap'):
        bits.append('%s strap' % spec['Strap'].split(',')[0].strip())
    if spec.get('Watch window'):
        bits.append('%s window' % spec['Watch window'])
    return ', '.join(bits)


def build_title(p, spec):
    if p.get('title'):
        return p['title']
    bits = []
    if spec.get('Case material'):
        bits.append('%s Case' % spec['Case material'].split(',')[0].strip())
    if spec.get('Water resistance'):
        bits.append('%s Water Resistant' % spec['Water resistance'])
    return '%s %s &ndash; %s' % (p['model'], p.get('type', 'watch').strip().capitalize(), ', '.join(bits))


def build_og_title(p):
    if p.get('og_title'):
        return p['og_title']
    return '%s %s &ndash; Specifications &amp; Wholesale' % (p['model'], p.get('type', 'watch').strip().capitalize())


def custom_note(p, spec):
    """定制卡 pd-note 的末句，沿用站点既有写法，按表壳材质区分起订量。"""
    base = 'Custom quantities are counted per colour and per model \u2014 they cannot be mixed across models.'
    case = (spec.get('Case material') or '').strip()
    if not case:
        return base
    strap = (spec.get('Strap') or '').split(',')[0].strip().lower()
    prof = '(%s case%s)' % (case, (', %s strap' % strap) if strap else '')
    if 'alloy' in case.lower():
        # v29：不写具体色数，只写合金壳颜色任选一种（避免与各型号实际颜色数不符）
        return base + (' For %s %s: dial design or logo from 100 pcs per colour, and any one alloy case colour from 100 pcs per colour.'
                       % (p['model'], prof))
    return base + (' For %s %s: dial design or logo from 200 pcs per colour.' % (p['model'], prof))


def build_detail(p, spec, images):
    tpl = open(TPL, encoding='utf-8').read()
    model = p['model']
    slug = slug_for(model, p.get('slug'))
    desc = build_desc(p, spec)
    material = build_material(p, spec)
    title = build_title(p, spec)
    sub = '%s%s' % (p.get('type', 'watch').strip().capitalize(),
                    (' &middot; %s water resistant' % spec['Water resistance']) if spec.get('Water resistance') else '')
    abs_imgs = [SITE + '/' + i.lstrip('/') for i in images]

    t = tpl

    # --- head ---
    t = re.sub(r'<title>.*?</title>', '<title>%s</title>' % title, t, count=1, flags=re.S)
    t = re.sub(r'(<meta name="description" content=")[^"]*(" />)', lambda m: m.group(1) + esc(desc) + m.group(2), t, count=1)
    t = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + SITE + '/products/' + slug + '.html' + m.group(2), t, count=1)
    t = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(build_og_title(p)) + m.group(2), t, count=1)
    t = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), t, count=1)
    t = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + SITE + '/products/' + slug + '.html' + m.group(2), t, count=1)
    t = re.sub(r'(<meta property="og:image" content=")[^"]*(")', lambda m: m.group(1) + abs_imgs[0] + m.group(2), t, count=1)

    # --- JSON-LD（Product + BreadcrumbList）---
    blocks = list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', t, re.S))
    if len(blocks) < 2:
        raise SystemExit('template json-ld not found')
    prod_blk = blocks[0]
    d = json.loads(prod_blk.group(1))
    d['name'] = '%s %s' % (model, p.get('type', 'watch').strip().capitalize())
    d['sku'] = model
    d['mpn'] = model.replace('SKMEI', '').strip()
    d['image'] = abs_imgs
    d['description'] = desc
    d['material'] = material
    new_prod = '<script type="application/ld+json">\n' + json.dumps(d, ensure_ascii=False, indent=4) + '\n    </script>'
    t = t[:prod_blk.start()] + new_prod + t[prod_blk.end():]

    blocks = list(re.finditer(r'<script type="application/ld\+json">(.*?)</script>', t, re.S))
    bc = blocks[1]
    b = json.loads(bc.group(1))
    b['itemListElement'][2]['name'] = model
    b['itemListElement'][2]['item'] = SITE + '/products/' + slug + '.html'
    new_bc = '<script type="application/ld+json">\n        ' + json.dumps(b, ensure_ascii=False, indent=4).replace('\n', '\n        ') + '\n    </script>'
    t = t[:bc.start()] + new_bc + t[bc.end():]

    # --- 图集（主图 + 缩略图）---
    g0 = t.find('<div class="pd-gallery">')
    g1 = t.find('<div class="pd-info">')
    if g0 < 0 or g1 < 0:
        raise SystemExit('gallery block not found')
    # v27：主图位已经是 images[0]，缩略图只放 images[1:]，同一张图不会出现两次
    thumbs = []
    for i, src in enumerate(images[1:], start=2):
        thumbs.append('                    <img src="/%s" alt="%s watch view %d" class="" data-full="/%s" loading="lazy" />'
                      % (src.lstrip('/'), model, i, src.lstrip('/')))
    gallery = ('<div class="pd-gallery">\n'
               '                <div class="pd-main">\n'
               '                    <img id="pdMain" src="/%s" alt="%s watch front view" width="800" height="800" fetchpriority="high" decoding="async" />\n'
               '                </div>\n'
               '                <div class="pd-thumbs">\n%s\n                </div>\n'
               '            </div>\n\n            ' % (images[0].lstrip('/'), model, '\n'.join(thumbs)))
    t = t[:g0] + gallery + t[g1:]

    # --- 标题 / 副标题 / 规格表 ---
    t = re.sub(r'<h1 class="pd-title">.*?</h1>', '<h1 class="pd-title">%s</h1>' % model, t, count=1, flags=re.S)
    t = re.sub(r'<p class="pd-sub">.*?</p>', '<p class="pd-sub">%s</p>' % sub, t, count=1, flags=re.S)
    rows = '\n'.join('                        <tr><th>%s</th><td>%s</td></tr>' % (esc(k), esc(v)) for k, v in p.get('specs') or [])
    t = re.sub(r'<table class="spec">.*?</table>', '<table class="spec">\n%s\n                    </table>' % rows, t, count=1, flags=re.S)

    # --- 颜色 ---
    chips = '\n'.join('                    <button type="button" class="color-chip" data-colour="%s">%s</button>' % (c, c)
                      for c in (p.get('colours') or []))
    t = re.sub(r'<div class="colors">.*?</div>', '<div class="colors">\n%s\n                    </div>' % chips, t, count=1, flags=re.S)

        # --- 定制卡 ---
    # 电子表（digital*）与多功能（multi-function*）沿用站点既有规则：定制卡为「现货批发」说明卡，不列阶梯表；其余品类仍是阶梯表
    cat = (p.get('cat') or '')
    if cat == 'led':
        # LED 不做定制：去掉定制阶梯卡和「Ask about customisation」按钮，询价区只留批发卡（单列铺满）
        t, n1 = re.subn(r'\r?\n\s*<div class="moq-card custom">.*?</div>', '', t, count=1, flags=re.S)
        t, n2 = re.subn(r'\r?\n\s*<a class="pd-cta pd-cta-alt"[^>]*>[^<]*</a>', '', t, count=1)
        if n1 != 1 or n2 != 1:
            raise SystemExit('led: custom card / custom button not found in template (%d/%d)' % (n1, n2))
        t = t.replace('<div class="moq-two">', '<div class="moq-two" style="grid-template-columns: 1fr;">', 1)
    elif cat == 'prayer':
        # 朝拜表沿用站点既有规则：定制卡为「Customisation enquiry」逐案询价卡，不列阶梯表
        m_custom = re.search(r'<div class="moq-card custom">.*?</div>', t, re.S)
        if not m_custom:
            raise SystemExit('custom moq card not found in template')
        prayer_card = ('<div class="moq-card custom">\n'
                       '                            <h3>Customisation enquiry</h3>\n'
                       '                            <ul>\n'
                       '                                <li>Functions, dial, logo, packing &mdash; tell us what you need</li>\n'
                       '                                <li>We review every request individually</li>\n'
                       '                                <li>We come back with what we can produce and the minimum quantity for your case</li>\n'
                       '                            </ul>\n'
                       '                            <p class="pd-note">Minimum quantities on this range depend on the change you ask for, so we quote them per project rather than publishing one number.</p>\n'
                       '                        </div>')
        t = t[:m_custom.start()] + prayer_card + t[m_custom.end():]
        t = t.replace('>Customise this model</a>', '>Customisation enquiry</a>')
    elif cat.startswith('digital') or cat.startswith('multi-function'):
        m_custom = re.search(r'<div class="moq-card custom">.*?</div>', t, re.S)
        if not m_custom:
            raise SystemExit('custom moq card not found in template')
        stock_card = ('<div class="moq-card custom">\n'
                      '                            <h3>Customisation</h3>\n'
                      '                            <ul>\n'
                      '                                <li>This range runs on stock wholesale</li>\n'
                      '                                <li>Send your target quantity and the customisation you need</li>\n'
                      '                                <li>We check it against your requirement and come back with the minimum order and the price</li>\n'
                      '                            </ul>\n'
                      '                            <p class="pd-note">Custom quantities are counted per colour and per model \u2014 they cannot be mixed across models.</p>\n'
                      '                        </div>')
        t = t[:m_custom.start()] + stock_card + t[m_custom.end():]
        t = t.replace('>Customise this model</a>', '>Ask about customisation</a>')
    else:
        # 模板里已带站点标准的批发卡 + 定制阶梯表，这里不动阶梯表，只把 pd-note 末句补成本型号的起订量说明
        old_note = '<p class="pd-note">Custom quantities are counted per colour and per model \u2014 they cannot be mixed across models.</p>'
        if old_note not in t:
            raise SystemExit('custom moq note not found in template')
        t = t.replace(old_note, '<p class="pd-note">%s</p>' % esc(custom_note(p, spec)), 1)

    # 模板里残留的旧型号（面包屑、询价链接、加入清单按钮）一并换成新型号
    from urllib.parse import quote
    t = t.replace('SKMEI%202487', quote(model)).replace('SKMEI 2487', model)

    # 模板里残留的旧型号（面包屑、询价链接、加入清单按钮）一并换成新型号
    from urllib.parse import quote
    t = t.replace('SKMEI%202487', quote(model)).replace('SKMEI 2487', model)

    return slug, t


def add_sitemap(slug, date):
    p = os.path.join(ROOT, 'sitemap.xml')
    s = open(p, encoding='utf-8').read()
    loc = SITE + '/products/' + slug + '.html'
    if loc in s:
        return 'sitemap: already there'
    entry = ('<url>\n<loc>%s</loc>\n<lastmod>%s</lastmod>\n<changefreq>monthly</changefreq>\n<priority>0.7</priority>\n</url>\n\n'
             % (loc, date))
    s = s.replace('</urlset>', entry + '</urlset>')
    open(p, 'w', encoding='utf-8').write(s)
    return 'sitemap: added'


def sync_products_html(pairs, path=None):
    """v31：把新品同步写进 products.html 源码（只补两处写死的数据，其余内容不动）

    1) window.DETAIL_SLUGS —— 「型号 -> 详情页文件名」对照表：卡片上的链接靠它拼成
       /products/<slug>.html；不在表里的型号，卡片会退回到 contact.html?model=... 询价链接。
    2) customNameMap —— 各子分类的型号数组：列表首屏（还没 fetch assets/products.json 之前）
       用它的长度和型号来铺卡片；只写 DETAIL_SLUGS 不写这里，弱网/存成单文件时卡片数会少。

    已存在的型号/slug 会跳过；找不到锚点就抛错（整批不写盘风格：由调用方打印后退出）。
    pairs: [(model, cat, slug), ...]
    """
    f = path or os.path.join(ROOT, 'products.html')
    with io.open(f, encoding='utf-8', newline='') as fh:
        s = fh.read()
    added_slug, added_name = [], []
    for model, cat, slug in pairs:
        key = '"%s":' % model
        if key not in s.split('window.DETAIL_SLUGS', 1)[-1].split('};', 1)[0]:
            anchor = 'window.DETAIL_SLUGS = {'
            if anchor not in s:
                raise SystemExit('products.html 里找不到 DETAIL_SLUGS 锚点')
            s = s.replace(anchor, anchor + '"%s":"%s",' % (model, slug), 1)
            added_slug.append(model)
        anchor2 = "'%s': [" % cat
        pos = s.find(anchor2)
        if pos < 0:
            raise SystemExit('products.html 的 customNameMap 里找不到分类: %s' % cat)
        head = s[pos + len(anchor2): pos + len(anchor2) + 1]
        seg_end = s.find(']', pos)
        if ("'%s'" % model) not in s[pos:seg_end]:
            if head == ']':
                s = s[:pos + len(anchor2)] + "'%s'" % model + s[pos + len(anchor2):]
            else:
                s = s[:pos + len(anchor2)] + "'%s'," % model + s[pos + len(anchor2):]
            added_name.append(model)
    if added_slug or added_name:
        with io.open(f, 'w', encoding='utf-8', newline='') as fh:
            fh.write(s)
    return added_slug, added_name


def load_items(path):
    """读一个 JSON 文件，支持三种写法：单个对象 / 对象数组 / {"products": [...]}"""
    obj = json.load(open(path, encoding='utf-8'))
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get('products'), list):
        return obj['products']
    if isinstance(obj, dict):
        return [obj]
    raise SystemExit('看不懂这个文件的内容: ' + path)


def check_one(p, data, existing_models, existing_slugs, pending_models, pending_slugs):
    """检查一条记录，返回 (错误列表, 计划写入的 dict)。"""
    errs = []
    model = (p.get('model') or '').strip()
    tag = model or '(没写 model)'
    if not model:
        return ['缺 model'], None
    p = dict(p)
    p['model'] = model
    cat = (p.get('cat') or '').strip()
    if cat not in data['_categories']:
        errs.append('%s: cat 不在分类里: %r（可选：%s）' % (tag, cat, ', '.join(data['_categories'])))
    images = p.get('images') or []
    if not images:
        errs.append('%s: images 不能为空' % tag)
    for i in images:
        if not os.path.exists(os.path.join(ROOT, i.replace('/', os.sep))):
            errs.append('%s: 图片不存在: %s' % (tag, i))
    if model in existing_models:
        errs.append('%s: products.json 里已经有这个型号' % tag)
    if model in pending_models:
        errs.append('%s: 这一个批次里出现了两次' % tag)
    slug = slug_for(model, p.get('slug'))
    if slug in existing_slugs or os.path.exists(os.path.join(ROOT, 'products', slug + '.html')):
        errs.append('%s: 详情页已存在: products/%s.html' % (tag, slug))
    if slug in pending_slugs:
        errs.append('%s: slug 和这批里另一条撞了: %s' % (tag, slug))
    added = p.get('added') or datetime.date.today().isoformat()
    return errs, {'p': p, 'model': model, 'cat': cat, 'images': images, 'slug': slug, 'added': added}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    if not args or '-h' in sys.argv or '--help' in sys.argv:
        print(__doc__)
        return
    items = []
    for f in args:
        items += load_items(f)
    if not items:
        raise SystemExit('没有要新增的条目')

    data = json.load(open(DATA, encoding='utf-8'))
    existing_models = set(x['model'] for x in data['products'])
    existing_slugs = set(x.get('slug') or '' for x in data['products'])
    pending_models = set()
    pending_slugs = set()
    errs = []
    plan = []
    for p in items:
        e, row = check_one(p, data, existing_models, existing_slugs, pending_models, pending_slugs)
        errs += e
        if row:
            pending_models.add(row['model'])
            pending_slugs.add(row['slug'])
            plan.append(row)
    if errs:
        print('有 %d 处问题，整批没有写入：' % len(errs))
        for e in errs:
            print('  - ' + e)
        raise SystemExit(1)

    if dry:
        print('将新增 %d 个型号（--dry，只检查，不写盘）：' % len(plan))
        for i, r in enumerate(plan, 1):
            print('  %d. %s  ->  %s  |  %s  |  %d 张图  |  products/%s.html'
                  % (i, r['model'], r['cat'], r['added'], len(r['images']), r['slug']))
        return

    for i, r in enumerate(plan, 1):
        p = r['p']
        rec = {'model': r['model'], 'cat': r['cat'], 'images': r['images'], 'added': r['added'], 'slug': r['slug']}
        # v32：规格 / 颜色 / 标题也写进 products.json 记录，详情页可由仓库数据完整重建（供 workflow 校验与生成）
        for k in ('type', 'title', 'desc', 'material', 'specs', 'colours'):
            if p.get(k):
                rec[k] = p[k]
        data['products'].append(rec)
        spec = {k: v for k, v in (p.get('specs') or [])}
        slug, html = build_detail(p, spec, r['images'])
        open(os.path.join(ROOT, 'products', slug + '.html'), 'w', encoding='utf-8').write(html)
        print('%d/%d  %s -> products/%s.html  |  %s' % (i, len(plan), r['model'], slug, add_sitemap(slug, r['added'])))

    json.dump(data, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sync_index_count(len(data['products']))
    print('products.json: +%d（本批共 %d 个型号）' % (len(plan), len(plan)))

    # v31：顺便把新品写进 products.html 源码的 DETAIL_SLUGS 与 customNameMap
    a_slug, a_name = sync_products_html([(r['model'], r['cat'], r['slug']) for r in plan])
    print('products.html: DETAIL_SLUGS +%d %s | customNameMap +%d %s'
          % (len(a_slug), a_slug, len(a_name), a_name))
    print('done. 本地预览确认后，自己 push 或让 Agent push。')


def sync_index_count(n):
    """首页的型号总数静态文字同步（data-catalogue-count 的默认值）"""
    p = os.path.join(ROOT, 'index.html')
    s = open(p, encoding='utf-8').read()
    shown = (str(n // 100) + '00+') if n >= 100 else str(n)
    s2 = re.sub(r'(data-catalogue-count>)[^<]+(<)', lambda m: m.group(1) + shown + m.group(2), s)
    if s2 != s:
        open(p, 'w', encoding='utf-8').write(s2)


if __name__ == '__main__':
    main()
