/* ============================================================
   询价清单（多款选择）
   - 任意页面点「+ Inquiry」把型号加入清单，存在 localStorage
   - 右下角浮动按钮显示件数，点击进入 /inquiry.html 统一下单
   - 详情页会自动带上当前选中的颜色
   ============================================================ */
(function () {
    'use strict';

    if (window.__SKMEI_CART_LOADED__) { return; }
    window.__SKMEI_CART_LOADED__ = true;

    var KEY = 'skmei_inquiry_v1';
    var MAX = 40;

    /* ---------- 界面提示按页面语种显示（EN / ES / AR） ---------- */
    var LANG = (document.documentElement.getAttribute('lang') || 'en').toLowerCase().slice(0, 2);
    var DICT = {
        en: {
            listFull: 'List is full (max {n} models).',
            pickOne: 'Please select at least one colour first.',
            pickOnProduct: 'Please select a colour on the product page first.',
            added: '{model} added',
            qtyUp: '{model} — quantity increased',
            hasOther: '{model} — already in the list in other colours; choose a colour on its product page',
            mixed: '{model} — {a} colour(s) added, {u} quantity increased',
            coloursAdded: '{model} · {n} colours added',
            oneAdded: '{model} · {c} added',
            bar: 'Inquiry list',
            barAria: 'Open inquiry list'
        },
        es: {
            listFull: 'La lista está llena (máximo {n} modelos).',
            pickOne: 'Selecciona al menos un color primero.',
            pickOnProduct: 'Selecciona un color en la página del producto primero.',
            added: '{model} añadido',
            qtyUp: '{model} — cantidad aumentada',
            hasOther: '{model} — ya está en la lista con otros colores; elige un color en su página de producto',
            mixed: '{model} — {a} color(es) añadido(s), {u} cantidad aumentada',
            coloursAdded: '{model} · {n} colores añadidos',
            oneAdded: '{model} · {c} añadido',
            bar: 'Lista de consulta',
            barAria: 'Abrir lista de consulta'
        },
        ar: {
            listFull: 'القائمة ممتلئة (الحد الأقصى {n} طراز).',
            pickOne: 'يرجى اختيار لون واحد على الأقل أولاً.',
            pickOnProduct: 'يرجى اختيار اللون في صفحة المنتج أولاً.',
            added: '{model} تمت الإضافة',
            qtyUp: '{model} — تمت زيادة الكمية',
            hasOther: '{model} — مضاف في القائمة بألوان أخرى؛ اختر اللون من صفحة المنتج',
            mixed: '{model} — تمت إضافة {a} لون وزيادة كمية {u}',
            coloursAdded: '{model} · تمت إضافة {n} ألوان',
            oneAdded: '{model} · تمت إضافة {c}',
            bar: 'قائمة الاستفسار',
            barAria: 'فتح قائمة الاستفسار'
        }
    };
    var TXT = DICT[LANG] || DICT.en;
    function T(key, map) {
        var s = TXT[key] || DICT.en[key] || '';
        if (!map) return s;
        return s.replace(/\{(\w+)\}/g, function (m, k) { return map[k] !== undefined ? map[k] : m; });
    }

    /* 颜色/数量规整：清单里一行 = 型号 + 一个颜色（或空颜色）。
       只有 同型号 + 同颜色 才合并成一行（数量相加）；不同颜色各占一行，各自填数量。 */
    function normColour(s) { return String(s || '').replace(/\s+/g, ' ').trim(); }

    function normalize(list) {
        var out = [];
        list.forEach(function (item) {
            if (!item || !item.model) { return; }
            var model = String(item.model).trim();
            if (!model) { return; }
            var colour = normColour(item.colour);
            var hit = null;
            for (var i = 0; i < out.length; i++) {
                if (out[i].model.toLowerCase() === model.toLowerCase() && String(out[i].colour || '').toLowerCase() === colour.toLowerCase()) { hit = out[i]; break; }
            }
            var qty = Number(item.qty) || 0;
            if (hit) {
                hit.qty = (Number(hit.qty) || 0) + qty;
            } else {
                out.push({ model: model, colour: colour, qty: qty });
            }
        });
        return out;
    }

    function read() {
        try {
            var raw = localStorage.getItem(KEY);
            var list = raw ? JSON.parse(raw) : [];
            return Array.isArray(list) ? normalize(list) : [];
        } catch (e) { return []; }
    }

    function write(list) {
        try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
        paint(list.length);
        document.dispatchEvent(new CustomEvent('skmei:cart', { detail: { count: list.length } }));
    }

    function keyOf(item) { return (item.model + '|' + (item.colour || '')).toLowerCase(); }

    /* 一行 = 型号 + 一个颜色：
       - 带颜色加入：同型号同颜色 → 数量相加；同型号空颜色行 → 补成这个颜色；其它情况新起一行
         （同型号已有别的颜色时另起一行，一个颜色一行）。
       - 不带颜色加入：同型号已有颜色行 → 不加入（返回 needcolour，提示去详情页选颜色）；
         已有空颜色行 → 数量相加；否则新起一行空颜色。 */
    function add(model, colour, qty) {
        if (!model) return false;
        var name = String(model).trim();
        if (!name) return false;
        colour = normColour(colour);
        var list = read();
        var ck = colour.toLowerCase();
        var same = [];
        for (var i = 0; i < list.length; i++) {
            if (String(list[i].model).toLowerCase() === name.toLowerCase()) { same.push(list[i]); }
        }
        if (colour) {
            for (var j = 0; j < same.length; j++) {
                if (normColour(same[j].colour).toLowerCase() === ck) {
                    same[j].qty = (Number(same[j].qty) || 0) + (Number(qty) || 0);
                    write(list);
                    return 'updated';
                }
            }
            for (var k = 0; k < same.length; k++) {
                if (!normColour(same[k].colour)) {
                    same[k].colour = colour;
                    same[k].qty = (Number(same[k].qty) || 0) + (Number(qty) || 0);
                    write(list);
                    return 'colours';
                }
            }
        } else {
            for (var m = 0; m < same.length; m++) {
                if (!normColour(same[m].colour)) {
                    same[m].qty = (Number(same[m].qty) || 0) + (Number(qty) || 0);
                    write(list);
                    return 'updated';
                }
            }
            if (same.length) { return 'needcolour'; }
        }
        if (list.length >= MAX) { toast(T('listFull', { n: MAX })); return false; }
        list.push({ model: name, colour: colour, qty: Number(qty) || 0 });
        write(list);
        return 'added';
    }

    function remove(k) {
        var list = read().filter(function (x) { return keyOf(x) !== k; });
        write(list);
    }

    function clear() { write([]); }

    function count() { return read().length; }

    /* ---------- 提示条 ---------- */
    var toastEl = null, toastTimer = null;
    function toast(text) {
        if (!toastEl) {
            toastEl = document.createElement('div');
            toastEl.className = 'sk-toast';
            document.body.appendChild(toastEl);
        }
        toastEl.textContent = text;
        toastEl.classList.add('on');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(function () { toastEl.classList.remove('on'); }, 2200);
    }

    /* ---------- 浮动按钮 ---------- */
    function paint(n) {
        // 页面若残留多个角标，只保留第一个，避免读到旧数字
        var all = document.querySelectorAll('.sk-cart');
        for (var i = 1; i < all.length; i++) { all[i].parentNode.removeChild(all[i]); }
        var bar = document.querySelector('.sk-cart');
        if (!bar) {
            bar = document.createElement('a');
            bar.className = 'sk-cart';
            bar.href = '/inquiry.html';
            bar.setAttribute('aria-label', T('barAria'));
            document.body.appendChild(bar);
        }
        bar.innerHTML = '<span class="sk-cart-icon">&#128203;</span><span class="sk-cart-text">' + T('bar') + '</span><span class="sk-cart-n">' + n + '</span>';
        bar.classList.toggle('on', n > 0);
        bar.setAttribute('data-count', String(n));
        avoidContactBar();
    }

    /* ---------- 避让产品页底部吸底联系条 ----------
       产品页（products.html）底部有一条固定的 .contact-bar（WhatsApp / WeChat / Email）。
       浮动按钮原本固定在右下角 bottom:18px，会压在联系条的按钮上，所以这里把按钮抬到联系条上方。 */
    function avoidContactBar() {
        var cart = document.querySelector('.sk-cart');
        if (!cart) return;
        var bar = document.querySelector('.contact-bar');
        if (!bar) {
            cart.style.bottom = '';
            return;
        }
        var gap = window.innerWidth <= 600 ? 10 : 14;
        cart.style.bottom = Math.round(bar.getBoundingClientRect().height + gap) + 'px';
    }

    function render() { paint(count()); }

    /* ---------- 未选颜色提示 ---------- */
    function needColour() {
        toast(T('pickOne'));
        var box = document.querySelector('.colors');
        if (box) {
            box.classList.remove('need-colour');
            void box.offsetWidth;
            box.classList.add('need-colour');
            try { box.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (err) {}
        }
    }

    /* ---------- 点击加入（颜色可多选，每个颜色单独一行进入表单） ---------- */
    document.addEventListener('click', function (e) {
        var btn = e.target.closest ? e.target.closest('.js-add-inquiry') : null;
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();

        var model = btn.getAttribute('data-model') || '';
        var box = btn.closest('.pd-info') || document;
        var picked = [];
        if (box.querySelectorAll) {
            var on = box.querySelectorAll('.color-chip.on');
            for (var i = 0; i < on.length; i++) { picked.push(on[i].getAttribute('data-colour')); }
        }
        if (!picked.length && btn.getAttribute('data-colour')) { picked.push(btn.getAttribute('data-colour')); }

        if (!picked.length) {
            if (document.querySelector('.color-chip')) { needColour(); return; }
            // 列表页卡片上的 +Inquiry 没有颜色可选：提示去产品页选颜色
            if (!(btn.closest && btn.closest('.pd-info'))) {
                toast(T('pickOnProduct'));
                return;
            }
            // 没有颜色可选的详情页（如不锈钢旧模板）：允许不带颜色加入
            var r0 = add(model, '', 0);
            if (r0 === 'added') { toast(T('added', { model: model })); }
            else if (r0 === 'updated') { toast(T('qtyUp', { model: model })); }
            else if (r0 === 'needcolour') { toast(T('hasOther', { model: model })); }
            return;
        }

        var added = 0, updated = 0;
        picked.forEach(function (c) {
            var r = add(model, c, 0);
            if (r === 'added') { added++; } else if (r === 'updated' || r === 'colours') { updated++; }
        });
        if (!added && !updated) { return; }
        if (added && updated) { toast(T('mixed', { model: model, a: added, u: updated })); }
        else if (added) { toast(picked.length > 1 ? T('coloursAdded', { model: model, n: picked.length }) : T('oneAdded', { model: model, c: picked[0] })); }
        else { toast(T('qtyUp', { model: model })); }
    });

    /* ---------- 样式 ---------- */
    var css = ''
        + '.sk-cart{position:fixed;right:18px;bottom:18px;z-index:9000;display:none;align-items:center;gap:8px;'
        + 'background:#0E1A2B;color:#fff;border-radius:2px;padding:11px 18px;text-decoration:none;'
        + 'font:600 14px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;'
        + 'box-shadow:0 8px 26px rgba(0,0,0,.28);transition:transform .2s,background .2s}'
        + '.sk-cart.on{display:inline-flex}'
        + '.sk-cart:hover{background:#9A7846;transform:translateY(-2px)}'
        + '.sk-cart-n{background:#B08D57;color:#fff;border-radius:999px;min-width:22px;height:22px;'
        + 'display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;padding:0 6px}'
        + '.sk-toast{position:fixed;left:50%;bottom:84px;transform:translate(-50%,12px);z-index:9500;'
        + 'background:rgba(16,24,32,.94);color:#fff;padding:11px 20px;border-radius:10px;'
        + 'font:500 14px/1.3 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;'
        + 'opacity:0;pointer-events:none;transition:opacity .25s,transform .25s;max-width:86vw;text-align:center}'
        + '.sk-toast.on{opacity:1;transform:translate(-50%,0)}'
        + '.pcard{position:relative}'
        + '.pcard .product-item{height:100%}'
        + '.pcard-add{position:absolute;top:10px;right:10px;z-index:3;border:none;border-radius:999px;'
        + 'background:rgba(255,255,255,.96);color:#0E1A2B;font:600 12px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;'
        + 'padding:7px 11px;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.14);opacity:0;transition:opacity .2s,background .2s,color .2s}'
        + '.pcard:hover .pcard-add,.pcard-add:focus{opacity:1}'
        + '.pcard-add:hover{background:#9A7846;color:#fff}'
        + '@media(hover:none){.pcard-add{opacity:1}}'
        + '@media(max-width:900px){.pcard-add{opacity:1}}'
        + '.pd-cta-add{background:#fff;color:#0E1A2B;border:2px solid #0E1A2B;border-radius:2px;cursor:pointer}'
        + '.pd-cta-add:hover{background:#9A7846;border-color:#9A7846;color:#fff}'
        + '.colors.need-colour{animation:sk-shake .38s}'
        + '@keyframes sk-shake{0%,100%{transform:translateX(0)}20%{transform:translateX(-5px)}40%{transform:translateX(5px)}60%{transform:translateX(-3px)}80%{transform:translateX(3px)}}'
        + '.sk-cart-icon{font-size:15px}'
        + '@media(max-width:600px){.sk-cart{padding:10px 14px;font-size:13px;right:12px;bottom:12px}'
        + '.sk-cart-text{display:none}}';

    var style = document.createElement('style');
    style.textContent = css;
    document.head.appendChild(style);

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', render);
    } else { render(); }

    // 视口变化（或联系条换行变高）时重新对齐浮动按钮
    window.addEventListener('resize', avoidContactBar);
    window.addEventListener('load', avoidContactBar);

    window.SKMEICart = { add: add, remove: remove, list: read, count: count, clear: clear, refresh: render,
                         keyOf: keyOf, toast: toast, needColour: needColour };
})();

/* ============================================================
   语言切换（EN / ES / AR）不再固定悬浮遮挡内容：
   - 手机端（<=768px）：放到页头（header）里；
   - 桌面端：放进页头导航 .nav-links 末尾，紧凑胶囊样式。
   ============================================================ */
(function () {
    function setupLangSwitch() {
        var sw = document.querySelector('.lang-switch');
        if (!sw) return;
        var bar = document.querySelector('header.top-bar') || document.querySelector('header');
        if (!bar) return;
        var mq = window.matchMedia ? window.matchMedia('(max-width: 768px)') : null;
        var isMobile = null;
        if (!document.getElementById('langSwitchCss')) {
            var st = document.createElement('style');
            st.id = 'langSwitchCss';
            st.textContent = '.nav-links .lang-switch a{font-size:13px!important;padding:0 2px!important;line-height:1.2!important;letter-spacing:0}' +
                             '.nav-links .lang-switch a::after{display:none!important}';
            document.head.appendChild(st);
        }

        function mobile() { return !!(mq && mq.matches); }

        function place() {
            if (mobile()) {
                if (sw.parentNode !== bar) { bar.appendChild(sw); }
                sw.style.position = 'static';
                sw.style.left = 'auto';
                sw.style.bottom = 'auto';
                sw.style.margin = '2px auto 6px';
                sw.style.order = '9';
                sw.style.boxShadow = 'none';
                sw.style.fontSize = '12px';
                sw.style.alignSelf = 'auto';
                sw.style.display = 'inline-flex';
            } else {
                var nav = document.querySelector('.nav-links');
                var host = nav || bar;
                if (sw.parentNode !== host) { host.appendChild(sw); }
                sw.style.position = 'static';
                sw.style.left = 'auto';
                sw.style.bottom = 'auto';
                sw.style.margin = nav ? '0 0 0 6px' : '0 0 0 10px';
                sw.style.order = '';
                sw.style.boxShadow = 'none';
                sw.style.fontSize = '13px';
                sw.style.padding = '4px 10px';
                sw.style.alignSelf = 'center';
                sw.style.display = 'inline-flex';
                sw.style.flexShrink = '0';
            }
            isMobile = mobile();
        }

        place();
        if (mq) {
            if (mq.addEventListener) { mq.addEventListener('change', place); }
            else if (mq.addListener) { mq.addListener(place); }
        }
        window.addEventListener('resize', function () {
            // 旧浏览器没有 matchMedia 变化事件时的兜底
            if (mobile() !== isMobile) { place(); }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', setupLangSwitch);
    } else {
        setupLangSwitch();
    }
})();

/* ============================================================
   产品页颜色预览：点颜色块时，主图区显示该颜色在色卡里的那一格；
   色卡自动检测失败的款（auto:false）显示整张色卡。
   ============================================================ */
(function () {
    var chips = document.querySelectorAll('.color-chip');
    var mainImg = document.getElementById('pdMain');
    if (!chips.length || !mainImg) return;
    var wrap = mainImg.parentElement;
    var slug = (location.pathname.split('/').pop() || '').replace('.html', '');
    var data = null, cardImg = null, current = null;
    var canvas = document.createElement('canvas');
    canvas.id = 'pdColourPreview';
    canvas.width = 800; canvas.height = 800;
    canvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:none;background:#fff;border-radius:12px;z-index:5;pointer-events:none';
    try { if (getComputedStyle(wrap).position === 'static') wrap.style.position = 'relative'; } catch (e) {}
    wrap.appendChild(canvas);
    function load() {
        if (data) return Promise.resolve();
        return fetch('/assets/colour_tiles.json').then(function (r) { return r.json(); }).then(function (j) { data = j; }).catch(function () {});
    }
    function draw(chip) {
        load().then(function () {
            var rec = data && data[slug];
            if (!rec || rec.no_preview) { canvas.style.display = 'none'; return; }
            if (!cardImg) {
                cardImg = new Image();
                cardImg.onload = function () { if (current) draw(current); };
                cardImg.src = rec.card;
            }
            if (!cardImg.complete || !cardImg.naturalWidth) return;
            var ctx = canvas.getContext('2d');
            ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 800, 800);
            var idx = Array.prototype.indexOf.call(chips, chip);
            var t = rec.auto && rec.tiles && rec.tiles[idx];
            var nw = cardImg.naturalWidth || 1200, nh = cardImg.naturalHeight || 1200;
            if (t) {
                // 整格显示（含表带），四周留 3% 余量，按比例缩放居中，不裁头尾
                var pad = Math.max(t[2], t[3]) * 0.03;
                var sx = Math.max(0, t[0] - pad), sy = Math.max(0, t[1] - pad);
                var sw = Math.min(nw - sx, t[2] + pad * 2), sh = Math.min(nh - sy, t[3] + pad * 2);
                var sc = 800 / Math.max(sw, sh);
                var dw = sw * sc, dh = sh * sc;
                ctx.drawImage(cardImg, sx, sy, sw, sh, (800 - dw) / 2, (800 - dh) / 2, dw, dh);
            } else {
                // 回退：整张色卡按真实宽高比「contain」居中，不被拉伸也不偏
                var s2 = 800 / Math.max(nw, nh);
                var w2 = nw * s2, h2 = nh * s2;
                ctx.drawImage(cardImg, 0, 0, nw, nh, (800 - w2) / 2, (800 - h2) / 2, w2, h2);
            }
            canvas.style.display = 'block';
        });
    }
    // 点缩略图切换主图时收起颜色预览，否则 canvas 会盖住新图，看起来像「点不动」
    document.querySelectorAll('.pd-thumbs img').forEach(function (t) {
        t.addEventListener('click', function () {
            canvas.style.display = 'none';
            current = null;
        });
    });
    chips.forEach(function (c) {
        c.addEventListener('click', function () {
            if (c.classList.contains('on')) { current = c; draw(c); return; }
            var on = document.querySelectorAll('.color-chip.on');
            if (on.length) { current = on[on.length - 1]; draw(current); }
            else { current = null; canvas.style.display = 'none'; }
        });
    });
})();
