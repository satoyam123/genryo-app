/* =========================================================
   利用統計（Firebase Analytics）とクラッシュ報告（Crashlytics）。Android アプリだけ
   - 記録の中身（体重・カロリー・食品名・写真・入力した文字）は送らない。送るのは「何をしたか」の種類だけ
   - 設定 → その他の設定 → プライバシー でオフにできる。EU・英国・スイスの端末は、本人がオンにするまで送らない
   - AndroidManifest で起動時の自動送信を止めてあり、ここで許可したときだけ有効にする
   - 本体には手を入れず、saveState() の前後で記録の数を比べてイベントを送る
   ========================================================= */
const KB_STATS_STORE = 'kb-stats';
const KB_CONSENT_REGIONS = /-(AT|BE|BG|HR|CY|CZ|DK|EE|FI|FR|DE|GR|HU|IE|IT|LV|LT|LU|MT|NL|PL|PT|RO|SK|SI|ES|SE|IS|LI|NO|GB|CH)$/i;
function kbStatsOn() {
  let v = null; try { v = localStorage.getItem(KB_STATS_STORE); } catch (e) {}
  if (v === 'on') return true;
  if (v === 'off') return false;
  const loc = (navigator.languages && navigator.languages[0]) || navigator.language || '';
  return !KB_CONSENT_REGIONS.test(loc); // 同意が必要な地域は、選ぶまでオフ
}
function kbStatsPlugins() { const P = nativePlugins(); return P && P.FirebaseAnalytics ? P : null; }
function kbStatsApply() {
  const P = kbStatsPlugins(); if (!P) return;
  const on = kbStatsOn();
  try { P.FirebaseAnalytics.setEnabled({ enabled: on }); } catch (e) {}
  try { if (P.FirebaseCrashlytics) P.FirebaseCrashlytics.setEnabled({ enabled: on }); } catch (e) {}
}
/** イベントを1つ送る（Android アプリで、利用統計がオンのときだけ）。params は種類を表す短い文字だけにする */
function kbTrack(name, params) {
  const P = kbStatsPlugins(); if (!P || !kbStatsOn()) return;
  try { P.FirebaseAnalytics.logEvent({ name, params: params || {} }); } catch (e) {}
}
kbStatsApply();

// 記録の数を saveState() の前後で比べる（復元やデータ削除で state ごと入れ替わったときは送らない）
(() => {
  const snap = () => {
    let meals = 0, strength = 0, cardio = 0;
    for (const a of Object.values(state.foods || {})) meals += (a || []).length;
    for (const a of Object.values(state.training || {})) for (const it of a || []) { if (it && it.part === 'cardio') cardio++; else strength++; }
    const ws = state.weights || {};
    return { ref: state, meals, strength, cardio, wKey: Object.keys(ws).length + ':' + Object.values(ws).reduce((s, v) => s + v, 0),
             contest: state.contestDate || null, onboarded: !!state.onboarded, backup: state.lastBackupAt || null };
  };
  let prev = snap();
  const orig = saveState;
  saveState = function () {
    const r = orig.apply(this, arguments);
    try {
      const now = snap();
      if (now.ref === prev.ref) {
        if (!prev.onboarded && now.onboarded) kbTrack('onboarding_complete', { goal: String(state.goalType || '') });
        if (now.meals > prev.meals) kbTrack('meal_logged');
        if (now.strength > prev.strength) kbTrack('workout_logged', { kind: 'strength' });
        if (now.cardio > prev.cardio) kbTrack('workout_logged', { kind: 'cardio' });
        if (now.wKey !== prev.wKey) kbTrack('weight_logged');
        if (now.contest && now.contest !== prev.contest) kbTrack('contest_date_set');
        if (now.backup && now.backup !== prev.backup) kbTrack('backup_done', { method: 'file' });
      }
      prev = now;
    } catch (e) {}
    return r;
  };
})();

// 設定：その他の設定 → プライバシー（Android アプリだけ。Web 版は何も送らないので出さない）
(() => {
  if (!nativePlugins()) return;
  const reset = document.getElementById('resetAll'), fold = reset && reset.closest('details');
  if (!fold) return;
  const L = {
    ja: ['プライバシー', '利用統計とクラッシュ報告を送る', '不具合の修正と改善のため、使った機能の種類（「食事を記録した」など）と異常終了の情報を送ります。体重・カロリー・食品名・写真・入力した文字は送りません。', 'プライバシーポリシー'],
    th: ['ความเป็นส่วนตัว', 'ส่งสถิติการใช้งานและรายงานข้อขัดข้อง', 'เพื่อแก้ไขและปรับปรุงแอป จะส่งเฉพาะประเภทของฟีเจอร์ที่ใช้ (เช่น "บันทึกมื้ออาหาร") และข้อมูลเมื่อแอปขัดข้อง ไม่ส่งน้ำหนัก แคลอรี่ ชื่ออาหาร รูปภาพ หรือข้อความที่พิมพ์', 'นโยบายความเป็นส่วนตัว'],
    en: ['Privacy', 'Send usage statistics and crash reports', 'To fix bugs and improve the app, it sends which features you use (for example "a meal was logged") and crash details. It never sends weights, calories, food names, photos or anything you type.', 'Privacy Policy'],
  }[LANG] || null;
  const T = L || ['Privacy', 'Send usage statistics and crash reports', '', 'Privacy Policy'];
  const d = document.createElement('details');
  d.className = 'fold sub-fold'; d.id = 'privacyFold';
  d.innerHTML = `<summary><h2>${T[0]}</h2></summary><p class="lead">${T[2]}</p>` +
    `<label class="check"><input type="checkbox" id="statsOn"> <span>${T[1]}</span></label>` +
    `<p class="muted" style="margin-top:10px"><a href="https://satoyam123.github.io/genryo-app/legal/privacy.html?lang=${LANG}" target="_blank" rel="noopener">${T[3]}</a></p>`;
  fold.before(d);
  const box = d.querySelector('#statsOn');
  box.checked = kbStatsOn();
  box.addEventListener('change', () => {
    try { localStorage.setItem(KB_STATS_STORE, box.checked ? 'on' : 'off'); } catch (e) {}
    kbStatsApply();
  });
})();
