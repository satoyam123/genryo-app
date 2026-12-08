/* =========================================================
   規約への同意（18歳以上・健康の免責）と規約ページへのリンク
   - 初回起動時（と規約の版を上げたとき）に全画面で同意を求める。同意は端末に保存
   - 設定の一番下（ビルド日の上）にプライバシーポリシー・利用規約・免責へのリンク
   本体（index.src.html）のグローバル（LANG, $）を使う。ページは legal/ にあり GitHub Pages で公開
   ========================================================= */
const LEGAL_BASE = 'https://satoyam123.github.io/genryo-app/legal/';
const LEGAL_VERSION = 1; // 規約の内容を大きく変えたら上げる（もう一度同意を求める）
const LEGAL_STORE = 'kb-legal-consent';
const LEGAL_MSG = {
  ja: {
    title: 'はじめる前に', b1: 'Kilobolt は記録と計画のためのツールです。<b>医療上の助言ではありません。</b>',
    b2: '食事制限や減量・増量、大会に向けた調整を始める前に、医師などの専門家に相談してください。',
    b3: 'カロリーや消費量などの数値は、計算式による<b>目安</b>です。',
    agree: '18歳以上で、{terms}と{privacy}に同意し、{health}を読みました', go: 'はじめる',
    privacy: 'プライバシーポリシー', terms: '利用規約', health: '健康に関する免責事項',
  },
  th: {
    title: 'ก่อนเริ่มใช้งาน', b1: 'Kilobolt เป็นเครื่องมือบันทึกและวางแผน <b>ไม่ใช่คำแนะนำทางการแพทย์</b>',
    b2: 'ปรึกษาแพทย์หรือผู้เชี่ยวชาญก่อนเริ่มควบคุมอาหาร ลดหรือเพิ่มน้ำหนัก หรือเตรียมตัวแข่งขัน',
    b3: 'ตัวเลขแคลอรี่และการใช้พลังงานเป็น<b>ค่าประมาณ</b>จากสูตรคำนวณ',
    agree: 'ฉันอายุ 18 ปีขึ้นไป ยอมรับ{terms}และ{privacy} และได้อ่าน{health}แล้ว', go: 'เริ่มใช้งาน',
    privacy: 'นโยบายความเป็นส่วนตัว', terms: 'ข้อกำหนดการใช้งาน', health: 'ข้อจำกัดความรับผิดด้านสุขภาพ',
  },
  en: {
    title: 'Before you start', b1: 'Kilobolt is a logging and planning tool. <b>It is not medical advice.</b>',
    b2: 'Talk to a doctor or qualified professional before starting a diet, weight loss or gain, or contest prep.',
    b3: 'Calorie and energy numbers are <b>estimates</b> from formulas.',
    agree: 'I am 18 or older, I agree to the {terms} and {privacy}, and I have read the {health}', go: 'Get started',
    privacy: 'Privacy Policy', terms: 'Terms of Use', health: 'Health Disclaimer',
  },
};
const LM = LEGAL_MSG[LANG] || LEGAL_MSG.en;
function legalUrl(doc) { return `${LEGAL_BASE}${doc}.html?lang=${LEGAL_MSG[LANG] ? LANG : 'en'}`; }
function legalLink(doc, key) { return `<a href="${legalUrl(doc)}" target="_blank" rel="noopener">${LM[key]}</a>`; }
function legalConsented() {
  try { const c = JSON.parse(localStorage.getItem(LEGAL_STORE)); return !!c && c.v >= LEGAL_VERSION; } catch (e) { return false; }
}

// 設定の一番下にリンク
(() => {
  const ver = document.getElementById('appVer'); if (!ver) return;
  const p = document.createElement('p');
  p.className = 'lg-links'; p.id = 'legalLinks';
  p.innerHTML = legalLink('privacy', 'privacy') + legalLink('terms', 'terms') + legalLink('health', 'health');
  ver.before(p);
})();

// 同意画面（同意するまで閉じられない。同意は端末にだけ保存）
(() => {
  if (legalConsented()) return;
  const el = document.createElement('div');
  el.className = 'lg-gate'; el.id = 'legalGate';
  el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-labelledby', 'legalTitle');
  const agree = LM.agree.replace('{terms}', legalLink('terms', 'terms')).replace('{privacy}', legalLink('privacy', 'privacy')).replace('{health}', legalLink('health', 'health'));
  el.innerHTML = `<div class="lg-card"><h2 id="legalTitle">${LM.title}</h2><ul><li>${LM.b1}</li><li>${LM.b2}</li><li>${LM.b3}</li></ul>` +
    `<label class="check"><input type="checkbox" id="legalAgree"> <span>${agree}</span></label>` +
    `<button class="btn" type="button" id="legalGo" disabled>${LM.go}</button></div>`;
  document.body.appendChild(el);
  const box = el.querySelector('#legalAgree'), go = el.querySelector('#legalGo');
  box.addEventListener('change', () => { go.disabled = !box.checked; });
  go.addEventListener('click', () => {
    if (!box.checked) return;
    try { localStorage.setItem(LEGAL_STORE, JSON.stringify({ v: LEGAL_VERSION, at: new Date().toISOString() })); } catch (e) {}
    el.remove();
  });
})();
