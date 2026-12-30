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
        if (t.getAttribute('data-confirmed') === '1') { return; }
        e.preventDefault();
        e.stopImmediatePropagation();
        openModal();
    }, true);

    applyMode();
    updateNotice();
})();
