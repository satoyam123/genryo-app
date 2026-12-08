/* =========================================================
   単位の切り替え（設定 → その他の設定 → 単位）と、HTMLに書かれた kg・cm の表示の置き換え
   換算の関数は 05-units.pre.js。切り替えたら言語と同じく読み込み直す
   ========================================================= */
(() => {
  const L = { ja: ['単位', 'kg・cm', 'lb・ft in'], th: ['หน่วย', 'kg・cm', 'lb・ft in'], en: ['Units', 'kg · cm', 'lb · ft in'] }[LANG] || ['Units', 'kg · cm', 'lb · ft in'];
  const langFold = document.getElementById('langSeg') && document.getElementById('langSeg').closest('details');
  if (langFold) {
    const d = document.createElement('details');
    d.className = 'fold sub-fold'; d.id = 'unitsFold';
    d.innerHTML = `<summary><h2>${L[0]}</h2><span class="fold-meta">${isLb() ? L[2] : L[1]}</span></summary>` +
      `<div class="seg light" id="unitsSeg" style="margin-top:12px"><button type="button" data-units="metric">${L[1]}</button><button type="button" data-units="imperial">${L[2]}</button></div>`;
    langFold.after(d);
    d.querySelectorAll('#unitsSeg button').forEach(b => {
      b.classList.toggle('on', b.dataset.units === unitsPref());
      b.addEventListener('click', () => {
        if (b.dataset.units === unitsPref()) return;
        setUnitsPref(b.dataset.units);
        try { sessionStorage.setItem(TAB_STORE, 'settings'); } catch (e) {}
        location.href = location.pathname + location.search;
      });
    });
  }
  if (!isLb()) return;
  // HTML に直接書いてある単位
  document.querySelectorAll('[data-i18n="weightKg"], [data-i18n="goalWeightKg"], [data-i18n="heightLabel"]').forEach(el => { el.textContent = unitText(el.textContent); });
  const trW = document.getElementById('trW');
  if (trW) { trW.step = '0.5'; trW.placeholder = '135'; trW.setAttribute('aria-label', unitText(trW.getAttribute('aria-label') || '')); const u = trW.nextElementSibling; if (u) u.textContent = 'lb'; }
  const vol = document.getElementById('tVolume'); if (vol && vol.nextElementSibling) vol.nextElementSibling.textContent = 'lb';
  const wv = document.getElementById('wValue'); if (wv) { wv.removeAttribute('min'); wv.removeAttribute('max'); wv.placeholder = '150.0'; }
  const gi = document.getElementById('goalInput'); if (gi) gi.placeholder = '160.0';
  const bw = document.getElementById('bWeight'); if (bw) bw.placeholder = '150.0';
  const bh = document.getElementById('bHeight');
  if (bh) { bh.inputMode = 'text'; bh.placeholder = `5'10"`; }
})();
