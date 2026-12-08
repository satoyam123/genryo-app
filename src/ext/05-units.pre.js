/* =========================================================
   単位（kg・cm ／ lb・ft in）の切り替え
   記録はいつも kg・cm で保存し、表示と入力のときだけ換算する（保存データとバックアップの形式は変わらない）。
   本体より先に読み込む（build.py が *.pre.js を本体のスクリプトの前に入れる）。どの関数も呼ばれた時点の設定を見る
   ========================================================= */
const UNITS_STORE = 'kb-units';
const KG_PER_LB = 0.45359237, CM_PER_IN = 2.54;
let unitsCache = null;
/** 'metric'（kg・cm）か 'imperial'（lb・ft in）。未設定なら端末の地域から決める（米国などは lb） */
function unitsPref() {
  if (unitsCache) return unitsCache;
  let v = null; try { v = localStorage.getItem(UNITS_STORE); } catch (e) {}
  if (v !== 'metric' && v !== 'imperial') {
    const loc = (navigator.languages && navigator.languages[0]) || navigator.language || '';
    v = /-(US|LR|MM)$/i.test(loc) ? 'imperial' : 'metric';
  }
  return (unitsCache = v);
}
function setUnitsPref(v) { unitsCache = v; try { localStorage.setItem(UNITS_STORE, v); } catch (e) {} }
function isLb() { return unitsPref() === 'imperial'; }
/** 重さの単位の表示（kg / lb） */
function wU() { return isLb() ? 'lb' : 'kg'; }
/** kg → 表示の単位の数 */
function kgTo(kg) { return isLb() ? kg / KG_PER_LB : kg; }
/** 表示の単位の数 → kg（lb は 0.01kg まで残し、表示に戻したときにずれないようにする） */
function toKg(v) { return isLb() ? Math.round(v * KG_PER_LB * 100) / 100 : v; }
/** 体重などを小数1桁で（kg のときは今までどおり toFixed(1)） */
function wFix(kg, digits = 1) { return kgTo(kg).toFixed(digits); }
/** 増減を符号つきで（signed と同じ形） */
function wSigned(kg, digits = 1) { return signed(kgTo(kg), digits); }
/** 挙上重量など（fmtNum と同じ形。lb は 0.1 まで） */
function wNum(kg) { return fmtNum(isLb() ? Math.round(kgTo(kg) * 10) / 10 : kg); }
/** ボリュームなど大きな数（整数） */
function wInt(kg) { return fmtInt(kgTo(kg)); }
/** 文言の「(kg)」「{v} kg」を lb にする（g/kg や「1kg≈7,700kcal」の説明はそのまま） */
function unitText(s) { return isLb() && typeof s === 'string' ? s.replace(/(\}\s?)kg(?![a-z])/g, '$1lb').replace(/([（(])kg([）)])/g, '$1lb$2').replace(/([（(])cm([）)])/g, '$1ft·in$2') : s; }
/** 重さの入力欄を確かめて kg で返す（checkNum と同じ使い方。範囲は表示の単位に直して見せる）。空欄で optional なら null、誤りなら NaN */
function checkW(id, { min, max, label, optional = false }) {
  const v = checkNum(id, { min: Math.floor(kgTo(min)), max: Math.ceil(kgTo(max)), unit: wU(), label, optional });
  return v === null || isNaN(v) ? v : toKg(v);
}
/** 入力欄に入れる体重（kg → 表示の単位、小数1桁） */
function wField(kg) { return kg === null || kg === undefined || kg === '' ? '' : kgTo(Number(kg)).toFixed(1); }
/** 入力欄に入れる挙上重量（端数を出さない） */
function liftVal(kg) { return isLb() ? String(Math.round(kgTo(kg) * 10) / 10) : String(kg); }

/* 身長：imperial では 5'10" の形（ft と in）。入力は 5'10 / 5 10 / 70（インチだけ）を受け付ける */
function cmToFtIn(cm) { const inch = Math.round(cm / CM_PER_IN); return `${Math.floor(inch / 12)}'${inch % 12}"`; }
function hField(cm) { return cm === null || cm === undefined || cm === '' ? '' : isLb() ? cmToFtIn(Number(cm)) : String(cm); }
/** 身長の文字 → cm（読めなければ NaN） */
function parseHeight(raw) {
  raw = String(raw ?? '').trim();
  if (!isLb()) return raw === '' ? NaN : Number(raw);
  const m = raw.match(/^(\d)\s*(?:'|′|ft|\s)\s*(\d{1,2}(?:\.\d)?)?\s*(?:"|″|in)?$/i);
  if (m) return Math.round((Number(m[1]) * 12 + Number(m[2] || 0)) * CM_PER_IN * 10) / 10;
  if (/^\d{2,3}(\.\d)?$/.test(raw)) return Math.round(Number(raw) * CM_PER_IN * 10) / 10; // インチだけ
  return NaN;
}
/** 身長の入力欄を確かめて cm で返す（checkNum と同じ使い方） */
function checkH(id, { min, max, label }) {
  if (!isLb()) return checkNum(id, { min, max, unit: 'cm', label });
  const raw = $(id).value.trim();
  if (raw === '') { setErr(id, t('errInput', { label })); return NaN; }
  const cm = parseHeight(raw);
  if (isNaN(cm) || cm < min || cm > max) { setErr(id, t('errRange', { min: cmToFtIn(min), max: cmToFtIn(max), unit: '' })); return NaN; }
  setErr(id, '');
  return cm;
}
/** 身長の入力欄の属性（imperial では 5'10" を文字で入れる） */
function hAttrs() { return isLb() ? `type="text" autocomplete="off" placeholder="5'10&quot;"` : 'type="number" inputmode="decimal" step="0.1" placeholder="170"'; }
/** 保存する体重（kg）。kg 入力は今までどおり 0.1kg、lb 入力は表示に戻してもずれないよう 0.01kg まで */
function wStore(kg) { return isLb() ? Math.round(kg * 100) / 100 : round1(kg); }
