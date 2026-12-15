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

    function read() {
        try {
            var raw = localStorage.getItem(KEY);
            var list = raw ? JSON.parse(raw) : [];
            return Array.isArray(list) ? list : [];
        } catch (e) { return []; }
    }

    function write(list) {
        try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
        paint(list.length);
        document.dispatchEvent(new CustomEvent('skmei:cart', { detail: { count: list.length } }));
    }

    function keyOf(item) { return (item.model + '|' + (item.colour || '')).toLowerCase(); }

    function add(model, colour, qty) {
        if (!model) return false;
        var list = read();
        var k = keyOf({ model: model, colour: colour });
        for (var i = 0; i < list.length; i++) {
            if (keyOf(list[i]) === k) {
                list[i].qty = (Number(list[i].qty) || 0) + (Number(qty) || 0);
                write(list);
                return 'updated';
            }
        }
        if (list.length >= MAX) { toast('List is full (max ' + MAX + ' models).'); return false; }
        list.push({ model: model, colour: colour || '', qty: Number(qty) || 0 });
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
            bar.setAttribute('aria-label', 'Open inquiry list');
            document.body.appendChild(bar);
        }
        bar.innerHTML = '<span class="sk-cart-icon">&#128203;</span><span class="sk-cart-text">Inquiry list</span><span class="sk-cart-n">' + n + '</span>';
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

    /* ---------- 点击加入 ---------- */
    document.addEventListener('click', function (e) {
        var btn = e.target.closest ? e.target.closest('.js-add-inquiry') : null;
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();

        var model = btn.getAttribute('data-model') || '';
        var box = btn.closest('.pd-info') || document;
        var chip = box.querySelector ? box.querySelector('.color-chip.on') : null;
        var colour = chip ? chip.getAttribute('data-colour') : (btn.getAttribute('data-colour') || '');

        var res = add(model, colour, 0);
        if (res === 'updated') toast(model + ' — quantity increased');
        else if (res === 'added') toast(model + (colour ? ' · ' + colour : '') + ' added');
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
                         keyOf: keyOf, toast: toast };
})();
