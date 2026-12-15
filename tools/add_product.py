# -*- coding: utf-8 -*-
"""SKMEI 官网：新增一个产品（写 products.json + 生成详情页 + 补 sitemap）

用法：
    python tools/add_product.py 新品.json        # 单个新品
    python tools/add_product.py 新品.json --dry  # 只看会改什么，不写盘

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
    # 颜色 / 起订这些数字按站点现行规则写：批发 20 pcs，定制按需求核算
    tail = 'Wholesale from 20 pcs, customisation quoted per requirement.'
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


def moq_block():
    """批发卡沿用站点现行写法；定制卡用「按客户数量与需求核算」的通用写法，不写死起订量。"""
    return '''<div class="moq-two">
                        <div class="moq-card">
                            <h3>Wholesale &mdash; stock models</h3>
                            <div class="big">20 <small>PCS MINIMUM</small></div>
                            <ul>
                                <li>Any models can be mixed to reach 20 pcs</li>
                                <li>Ready stock, shipped from our warehouse</li>
                                <li>Colour availability depends on current inventory</li>
                            </ul>
                        </div>
                        <div class="moq-card custom">
                            <h3>Customisation enquiry</h3>
                            <ul>
                                <li>Functions, dial, logo, packing &mdash; tell us what you need</li>
                                <li>We review every request individually</li>
                                <li>We come back with what we can produce and the minimum quantity for your case</li>
                            </ul>
                            <p class="pd-note">Minimum quantities depend on the change you ask for, so we confirm the minimum order and the price against your requirement.</p>
                        </div>
                    </div>

                '''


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
    thumbs = []
    for i, src in enumerate(images):
        thumbs.append('                    <img src="/%s" alt="%s watch view %d" class="%s" data-full="/%s" loading="lazy" />'
                      % (src.lstrip('/'), model, i + 1, 'on' if i == 0 else '', src.lstrip('/')))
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

    # --- 起订量两张卡 ---
    m0 = t.find('<div class="moq-two">')
    m1 = t.find('<div class="pd-cta-row">')
    if m0 < 0 or m1 < 0:
        raise SystemExit('moq block not found')
    t = t[:m0] + moq_block() + t[m1:]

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


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    if not args:
        print(__doc__)
        return
    p = json.load(open(args[0], encoding='utf-8'))
    model = p['model'].strip()
    cat = p['cat'].strip()
    images = p.get('images') or []
    if not images:
        raise SystemExit('images 不能为空')
    for i in images:
        if not os.path.exists(os.path.join(ROOT, i)):
            raise SystemExit('图片不存在: ' + i)
    spec = {k: v for k, v in (p.get('specs') or [])}
    data = json.load(open(DATA, encoding='utf-8'))
    if cat not in data['_categories']:
        raise SystemExit('cat 不在分类里: ' + cat + '（可选：' + ', '.join(data['_categories']) + '）')
    if any(x['model'] == model for x in data['products']):
        raise SystemExit('products.json 里已经有 ' + model)
    slug = slug_for(model, p.get('slug'))
    page = os.path.join(ROOT, 'products', slug + '.html')
    if os.path.exists(page):
        raise SystemExit('详情页已存在: ' + page)

    added = p.get('added') or datetime.date.today().isoformat()

    if dry:
        print('would add', model, '->', cat, 'date', added, 'images', len(images), 'slug', slug)
        return

    rec = {'model': model, 'cat': cat, 'images': images, 'added': added, 'slug': slug}
    if p.get('type'):
        rec['type'] = p['type']
    data['products'].append(rec)
    json.dump(data, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    slug, html = build_detail(p, spec, images)
    open(page, 'w', encoding='utf-8').write(html)

    print('products.json: +1 (%s)' % model)
    print('detail page : products/%s.html' % slug)
    print(add_sitemap(slug, added))


if __name__ == '__main__':
    main()
