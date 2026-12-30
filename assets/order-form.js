/* ============================================================
   询价表单：收货方式二选一（客户地址 / 中国货代）+ 国家限制
   - 地址模式：街道地址、城市必填；邮编选填
   - 货代模式：隐藏地址字段，必填货代城市，可填货代名称/地址
   - 埃及、印度：只接受定制 logo（Custom OEM/ODM），选 Wholesale 会被拦下
   - 土耳其：必须选中国货代，选客户地址会被拦下
   页面上的提示文字放在 #msgEgypt / #msgIndia / #msgTurkey 里，随页面语种翻译。
   ============================================================ */
(function () {
    var form = document.getElementById('inquiryForm');
    if (!form) return;

    var direct = document.getElementById('addrDirect');
    var fwd = document.getElementById('addrForwarder');
    var directBox = document.getElementById('directFields');
    var fwdBox = document.getElementById('forwarderFields');
    var directIds = ['address', 'city', 'state', 'postcode'];
    var fwdIds = ['fwCity', 'fwName', 'fwAddr'];

    /* 界面提示按页面语种（EN / ES / AR） */
    var PL = (document.documentElement.getAttribute('lang') || 'en').toLowerCase().slice(0, 2);
    var QTY_TXT = {
        en: { msg: 'Please enter a quantity for each colour.', ph: 'pcs' },
        es: { msg: 'Introduce una cantidad para cada color.', ph: 'uds' },
        ar: { msg: 'يرجى إدخال الكمية لكل لون.', ph: 'قطعة' }
    }[PL] || { msg: 'Please enter a quantity for each colour.', ph: 'pcs' };

    /* 浏览器原生的“请填写此字段”跟随浏览器语言，这里改成按页面语言的提示 */
    var VAL_TXT = {
        en: { missing: 'Please fill in this field.', check: 'Please tick this box to continue.', qty: 'Please enter a quantity (at least 1).', email: 'Please enter a valid email address.' },
        es: { missing: 'Rellena este campo.', check: 'Marca esta casilla para continuar.', qty: 'Introduce una cantidad (al menos 1).', email: 'Introduce un correo electrónico válido.' },
        ar: { missing: 'يرجى تعبئة هذا الحقل.', check: 'يرجى تحديد هذا المربع للمتابعة.', qty: 'يرجى إدخال الكمية (1 على الأقل).', email: 'يرجى إدخال بريد إلكتروني صحيح.' }
    }[PL] || { missing: 'Please fill in this field.', check: 'Please tick this box to continue.', qty: 'Please enter a quantity (at least 1).', email: 'Please enter a valid email address.' };

    function isQtyField(el) {
        return !!(el && el.type === 'number' && (el.hasAttribute('data-colour') || (el.closest && el.closest('.sel-row'))));
    }

    form.addEventListener('invalid', function (e) {
        var el = e.target;
        if (!el || !el.setCustomValidity) return;
        var msg = '';
        if (isQtyField(el)) {
            msg = VAL_TXT.qty;
        } else if (el.validity && el.validity.valueMissing) {
            msg = el.type === 'checkbox' ? VAL_TXT.check : VAL_TXT.missing;
        } else if (el.validity && el.validity.typeMismatch && el.type === 'email') {
            msg = VAL_TXT.email;
        }
        el.setCustomValidity(msg);
    }, true);
    form.addEventListener('input', function (e) {
        if (e.target && e.target.setCustomValidity) e.target.setCustomValidity('');
    }, true);
    form.addEventListener('change', function (e) {
        if (e.target && e.target.setCustomValidity) e.target.setCustomValidity('');
    }, true);

    function isFwd() { return !!(fwd && fwd.checked); }

    function setBox(box, on) { if (box) box.style.display = on ? 'contents' : 'none'; }

    function applyMode() {
        var f = isFwd();
        setBox(directBox, !f);
        setBox(fwdBox, f);
        directIds.forEach(function (id) {
            var el = document.getElementById(id);
            if (el) el.disabled = f;
        });
        fwdIds.forEach(function (id) {
            var el = document.getElementById(id);
            if (!el) return;
            el.disabled = !f;
            if (id === 'fwCity') el.required = f;
        });
        if (isFwd() && directBox) directBox.style.display = 'none';
        if (direct) direct.required = false;
        if (fwd) fwd.required = false;
        updateNotice();
    }

    if (direct) direct.addEventListener('change', applyMode);
    if (fwd) fwd.addEventListener('change', applyMode);

    var country = document.getElementById('country');
    var nEgy = document.getElementById('msgEgypt');
    var nInd = document.getElementById('msgIndia');
    var nTur = document.getElementById('msgTurkey');
    var wholesale = document.getElementById('svcWholesale');
    var custom = document.getElementById('svcCustom');

    function norm(s) {
        s = String(s || '').toLowerCase();
        try { s = s.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); } catch (e) {}
        return s.replace(/^\s+|\s+$/g, '');
    }

    function kind() {
        var v = norm(country ? country.value : '');
        if (!v) return '';
        if (v.indexOf('egypt') === 0 || v.indexOf('egipt') === 0 || v.indexOf('مصر') >= 0 || v.indexOf('埃及') >= 0) return 'egypt';
        if (v.indexOf('india') === 0 || v.indexOf('الهند') >= 0 || v.indexOf('印度') >= 0) return 'india';
        if (v.indexOf('turk') === 0 || v.indexOf('turqu') === 0 || v.indexOf('ترك') >= 0 || v.indexOf('土耳其') >= 0) return 'turkey';
        return '';
    }

    function updateNotice() {
        var k = kind();
        if (nEgy) nEgy.hidden = k !== 'egypt';
        if (nInd) nInd.hidden = k !== 'india';
        if (nTur) nTur.hidden = !(k === 'turkey' && !isFwd());
    }

    if (country) {
        country.addEventListener('input', updateNotice);
        country.addEventListener('change', updateNotice);
    }
    if (wholesale) wholesale.addEventListener('change', updateNotice);
    if (custom) custom.addEventListener('change', updateNotice);

    /* ---------- 提交前确认：款式/颜色可以多选，是否已选完，避免多次发送 ---------- */
    var modal = document.getElementById('submitConfirm');
    var btnSend = document.getElementById('confirmSend');
    var btnCancel = document.getElementById('confirmCancel');

    function closeModal() { if (modal) modal.style.display = 'none'; }
    function openModal() {
        if (!modal) return;
        modal.style.display = 'flex';
        if (btnCancel) { try { btnCancel.focus(); } catch (err) {} }
    }
    if (btnCancel) btnCancel.addEventListener('click', closeModal);
    if (btnSend) btnSend.addEventListener('click', function () {
        closeModal();
        form.setAttribute('data-confirmed', '1');
        setTimeout(function () { form.removeAttribute('data-confirmed'); }, 2000);
        if (form.requestSubmit) { form.requestSubmit(); }
        else { form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); }
    });
    if (modal) modal.addEventListener('click', function (ev) { if (ev.target === modal) closeModal(); });
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') closeModal(); });

    document.addEventListener('submit', function (e) {
        var t = e.target;
        if (!t || t.id !== 'inquiryForm') return;
        var k = kind();
        var blockMsg = null;
        if ((k === 'egypt' || k === 'india') && wholesale && wholesale.checked) {
            blockMsg = k === 'egypt' ? nEgy : nInd;
        } else if (k === 'turkey' && !isFwd()) {
            blockMsg = nTur;
        }
        if (blockMsg) {
            e.preventDefault();
            e.stopImmediatePropagation();
            updateNotice();
            blockMsg.hidden = false;
            if (blockMsg.scrollIntoView) {
                try { blockMsg.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (err) {}
            }
            return;
        }
        /* 每个款式/颜色都要填数量（大于 0）才能进入确认与提交 */
        var emptyQty = null;
        var qBoxes = document.querySelectorAll('#selList .sel-row, #colourRows > div');
        for (var i = 0; i < qBoxes.length; i++) {
            var qi = qBoxes[i].querySelector('input');
            if (qi && !qi.disabled && !(Number(qi.value) > 0)) { emptyQty = qi; break; }
        }
        if (emptyQty) {
            e.preventDefault();
            e.stopImmediatePropagation();
            try { emptyQty.focus(); } catch (err) {}
            emptyQty.style.borderColor = '#d9534f';
            if (emptyQty.scrollIntoView) {
                try { emptyQty.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (err2) {}
            }
            if (window.SKMEICart && window.SKMEICart.toast) { window.SKMEICart.toast(QTY_TXT.msg); }
            return;
        }
        if (t.getAttribute('data-confirmed') === '1') { return; }
        e.preventDefault();
        e.stopImmediatePropagation();
        openModal();
    }, true);

    /* ---------- 从产品页带多个颜色过来时：每个颜色单独一行 + 各自填数量 ---------- */
    (function initColourRows() {
        var cf = document.getElementById('colourField');
        var wrap = document.getElementById('colourRowsWrap');
        var box = document.getElementById('colourRows');
        if (!cf || !wrap || !box) return;
        var raw = (cf.value || '').replace(/^\s+|\s+$/g, '');
        if (!raw) return;
        var parts = raw.indexOf('|') >= 0 ? raw.split('|') : raw.split(/,\s*/);
        var list = [];
        parts.forEach(function (p) { p = p.replace(/^\s+|\s+$/g, ''); if (p) list.push(p); });
        if (!list.length) return;

        var cc = document.getElementById('chipColour');
        if (cc) cc.textContent = '';

        function sync() {
            var arr = [];
            box.querySelectorAll('input[data-colour]').forEach(function (inp) {
                var c = inp.getAttribute('data-colour');
                var q = (inp.value || '').replace(/^\s+|\s+$/g, '');
                arr.push(q ? (c + ' \u2014 ' + q + ' pcs') : c);
            });
            cf.value = arr.join(' | ');
        }

        box.innerHTML = '';
        list.forEach(function (c) {
            var row = document.createElement('div');
            row.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 0;border-bottom:1px solid #e7edf4';
            var name = document.createElement('span');
            name.style.cssText = 'flex:1;font-size:14px;color:#1d3244';
            name.textContent = c;
            var input = document.createElement('input');
            input.type = 'number';
            input.min = '1';
            input.step = '1';
            input.required = true;
            input.placeholder = QTY_TXT.ph;
            input.setAttribute('data-colour', c);
            input.style.cssText = 'width:120px;padding:8px 10px;border:1px solid #c9d5e1;border-radius:8px;font-size:14px;text-align:center';
            input.addEventListener('input', function () {
                this.style.borderColor = '#c9d5e1';
                sync();
            });
            row.appendChild(name);
            row.appendChild(input);
            box.appendChild(row);
        });
        wrap.hidden = false;

        // 单色数量由上面各行填写，原来的「Estimated Quantity」总数量字段隐藏并停用
        var qEl = document.getElementById('quantity');
        if (qEl) {
            var qfw = qEl.closest ? qEl.closest('.field') : null;
            if (qfw) qfw.style.display = 'none';
            qEl.disabled = true;
        }
    })();

    applyMode();
    updateNotice();
})();
