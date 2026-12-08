"""主要な操作が壊れていないかを確かめるテスト。
使い方:  python3 scripts/build.py && python3 tests/smoke.py
必要なもの:  pip install playwright && playwright install chromium
"""
import json, os, sys, traceback
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + os.path.join(ROOT, 'index.html')
BASE = {"onboarded": True, "weights": {}, "foods": {}, "training": {}}
TESTS = []
def test(fn): TESTS.append(fn); return fn

def open_app(browser, state=BASE, lang='ja', errs=None, units='metric'):
    pg = browser.new_page(viewport={'width': 412, 'height': 915})
    pg.on('pageerror', lambda e: errs.append(str(e)) if errs is not None else None)
    pg.goto(f'{URL}?lang={lang}&splash=0')  # 起動アニメーションはテストでは出さない
    pg.evaluate("localStorage.clear(); localStorage.setItem('kb-legal-consent', JSON.stringify({v: 99}))")  # 規約への同意は済みとして開く
    if state is not None:
        pg.evaluate(f"localStorage.setItem('genryo-app-v1', {json.dumps(json.dumps(state))}); localStorage.setItem('genryo-dial-learned2','1')")
    pg.evaluate(f"localStorage.setItem('kb-units', {json.dumps(units)})")  # テストの端末は米国設定なので、単位は明示する
    pg.reload(); pg.wait_for_timeout(600)
    return pg

def stored(pg): return pg.evaluate("JSON.parse(localStorage.getItem('genryo-app-v1'))")
def today(pg): return pg.evaluate("todayStr()")
def days_ago(pg, n): return pg.evaluate(f"addDays(todayStr(), -{n})")

@test
def first_launch_shows_onboarding_and_can_skip(b, errs):
    pg = open_app(b, state=None, errs=errs)
    assert pg.is_visible('#onboard')
    for step in range(4, 8):  # 画面デモのページがエラーなく描ける
        pg.evaluate(f"ob.step={step}; renderOnboarding()")
        assert pg.locator('#obBody .demo').count() == 1, step
    pg.click('#obSkip'); pg.wait_for_timeout(400)
    assert not pg.is_visible('#onboard')

@test
def add_food_updates_total_and_storage(b, errs):
    pg = open_app(b, errs=errs)
    pg.click('#fOpen'); pg.wait_for_timeout(400)
    pg.fill('#fName', '鶏むね肉'); pg.fill('#fKcal', '165'); pg.fill('#fP', '31')
    pg.click('#fAdd'); pg.wait_for_timeout(1200)
    items = stored(pg)['foods'][today(pg)]
    assert len(items) == 1 and items[0]['kcal'] == 165 and items[0]['p'] == 31, items
    assert pg.inner_text('#fTotal').replace(',', '') == '165'

@test
def current_meal_can_be_collapsed(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("addFoodItem({name:'x', kcal:100, cat:'m1'})"); pg.wait_for_timeout(300)
    q = "document.querySelector('#foodList .meal-grp.cur').classList.contains('open')"
    assert pg.evaluate(q)
    pg.click('#foodList .meal-grp.cur .cat-h'); assert not pg.evaluate(q)
    pg.click('#foodList .meal-grp.cur .cat-h'); assert pg.evaluate(q)

@test
def target_ring_uses_tolerance_setting(b, errs):
    st = dict(BASE, bmr={"sex": "male", "age": 35, "height": 172, "weight": 78, "formula": "nihn", "activity": "1.55", "deficit": 500, "bmr": 1650, "tdee": 3019, "targetIntake": 2519})
    pg = open_app(b, st, errs=errs)
    pg.evaluate("addFoodItem({name:'x', kcal:2440, cat:'m1'})"); pg.wait_for_timeout(300)
    near = "document.getElementById('kcalRing').classList.contains('near')"
    assert not pg.evaluate(near)            # 初期値は±50：−79は達成ではない
    pg.evaluate("$('bTol').value='100'; $('bTol').dispatchEvent(new Event('change'))")
    assert pg.evaluate(near) and stored(pg)['kcalTol'] == 100
    pg.evaluate("$('bTol').value='999'; $('bTol').dispatchEvent(new Event('change'))")
    assert stored(pg)['kcalTol'] == 100     # 範囲外は保存しない

@test
def save_weight(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('weight')"); pg.click('#wOpenForm'); pg.wait_for_timeout(300)
    pg.fill('#wValue', '78.4'); pg.click('#wSave'); pg.wait_for_timeout(400)
    assert stored(pg)['weights'][today(pg)] == 78.4

@test
def pounds_are_shown_and_entered_but_kilograms_are_stored(b, errs):
    pg = open_app(b, lang='en', errs=errs, units='imperial')
    # 体重：180.0 lb と入れると kg で保存し、表示は 180.0 lb のまま
    pg.evaluate("showTab('weight')"); pg.click('#wOpenForm'); pg.wait_for_timeout(300)
    pg.fill('#wValue', '180.0'); pg.click('#wSave'); pg.wait_for_timeout(400)
    kg = stored(pg)['weights'][today(pg)]
    assert abs(kg - 81.65) < 0.01, kg
    assert pg.inner_text('#stLatest').replace('\n', '') == '180.0lb'
    assert '180.0lb' in pg.text_content('#weightList')
    pg.evaluate(f"editWeight('{today(pg)}')"); assert pg.input_value('#wValue') == '180.0'
    assert 'lb' in pg.inner_text('label[for="wValue"]')
    # トレーニング：225 lb × 5
    pg.evaluate("showTab('train')"); pg.click('#trOpen'); pg.wait_for_timeout(300)
    pg.fill('#trEx', 'Bench'); pg.fill('#trW', '225'); pg.fill('#trR', '5'); pg.click('#trAddSet'); pg.wait_for_timeout(500)
    it = stored(pg)['training'][today(pg)][0]
    assert abs(it['w'] - 102.06) < 0.01, it
    assert '225 lb × 5' in pg.inner_text('#trList'), pg.inner_text('#trList')
    assert pg.evaluate("fmtSet({w: 102.06, r: 5})") == '225 lb × 5'
    # 文言：重さの単位だけ変わり、g/kg（体重あたりのたんぱく質）は変わらない
    assert pg.evaluate("t('goalShort', { v: '160.0' })").endswith('160.0 lb')
    assert pg.evaluate("t('rvProteinV', { g: 150, k: '2.0' })").endswith('g/kg)')
    # 身長：5'10" → 177.8cm、表示は 5'10"
    assert pg.evaluate("parseHeight(`5'10\"`)") == 177.8 and pg.evaluate("parseHeight('5 10')") == 177.8 and pg.evaluate("parseHeight('70')") == 177.8
    assert pg.evaluate("hField(177.8)") == '5\'10"'
    # 設定で kg に戻せる（読み込み直して kg 表示）
    pg.evaluate("showTab('settings')"); pg.wait_for_timeout(200)
    assert pg.locator('#unitsSeg button.on').get_attribute('data-units') == 'imperial'
    pg.evaluate("document.querySelector('#unitsSeg [data-units=metric]').click()"); pg.wait_for_timeout(800)
    pg.evaluate("showTab('weight')"); pg.wait_for_timeout(200)
    assert pg.inner_text('#stLatest').replace('\n', '') == '81.7kg'

@test
def onboarding_in_pounds_saves_kilograms(b, errs):
    pg = open_app(b, state=None, lang='en', errs=errs, units='imperial')
    pg.evaluate("ob.sex = 'male'; ob.age = '30'; ob.height = `5'10\"`; ob.weight = '180'; ob.goalW = '170'; ob.activity = '1.55'; obSave()")
    st = stored(pg)
    assert st['bmr']['height'] == 177.8 and abs(st['bmr']['weight'] - 81.65) < 0.01 and abs(st['goalWeight'] - 77.11) < 0.01, st['bmr']

@test
def segmented_controls_keep_full_width(b, errs):
    pg = open_app(b, dict(BASE, weights={"2026-01-01": 80}), errs=errs)
    pg.evaluate("showTab('weight')"); pg.wait_for_timeout(300)
    for p_ in ['month', '3month', 'all']:
        pg.click(f'#periodSeg button[data-p="{p_}"]'); pg.wait_for_timeout(250)
        w = pg.evaluate("document.getElementById('periodSeg').getBoundingClientRect().width")
        assert w > 300, (p_, w)

@test
def add_set_logs_starts_timer_and_closes_keyboard(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('train')"); pg.click('#trOpen'); pg.wait_for_timeout(300)
    pg.fill('#trEx', 'ベンチプレス'); pg.fill('#trW', '60'); pg.fill('#trR', '8')
    pg.focus('#trR'); pg.click('#trAddSet'); pg.wait_for_timeout(400)
    sets = stored(pg)['training'][today(pg)]
    assert len(sets) == 1 and sets[0]['w'] == 60 and sets[0]['r'] == 8, sets
    # 下の休憩バーは廃止。代わりに上のタイマーが0から自動で動き出す
    assert pg.locator('#restBar').count() == 0
    assert pg.evaluate("!!sw.start && swElapsed() < 2000") and 'running' in pg.get_attribute('#swOpen', 'class')
    assert pg.evaluate("document.activeElement.tagName") == 'BODY'
    pg.click('#trAddSet'); pg.wait_for_timeout(300)   # 値が残っているので押すだけで次のセット
    assert len(stored(pg)['training'][today(pg)]) == 2

@test
def exercise_prefills_from_previous_session(b, errs):
    pg0 = open_app(b, errs=errs); d = days_ago(pg0, 3); pg0.close()
    st = dict(BASE, training={d: [{"id": "t1", "part": "chest", "ex": "ベンチプレス", "w": 80, "r": 8}]})
    pg = open_app(b, st, errs=errs)
    pg.evaluate("showTab('train')"); pg.click('#trOpen'); pg.wait_for_timeout(300)
    pg.fill('#trEx', 'ベンチプレス'); pg.dispatch_event('#trEx', 'change'); pg.wait_for_timeout(200)
    assert pg.input_value('#trW') == '80' and pg.input_value('#trR') == '8'

@test
def personal_best_badge_and_strength_trend(b, errs):
    pg0 = open_app(b, errs=errs); ds = [days_ago(pg0, n) for n in (40, 33, 12, 5)]; pg0.close()
    tr = {d: [{"id": f"s{i}", "part": "chest", "ex": "Bench", "w": w, "r": 8}] for i, (d, w) in enumerate(zip(ds, (70, 72.5, 75, 77.5)))}
    tr[ds[0]].append({"id": "hi", "part": "chest", "ex": "Bench", "w": 40, "r": 30})   # 13回以上は推定の対象外
    pg = open_app(b, dict(BASE, training=tr), lang='en', errs=errs)
    assert abs(pg.evaluate("e1rm({w:100,r:1})") - 100) < 1e-9 and abs(pg.evaluate("e1rm({w:60,r:10})") - 80) < 1e-9
    assert pg.evaluate("e1rm({w:40,r:30})") == 0
    pg.evaluate("showTab('train')"); pg.click('#trOpen'); pg.wait_for_timeout(300)
    pg.fill('#trEx', 'Bench'); pg.dispatch_event('#trEx', 'change')
    pg.fill('#trW', '70'); pg.fill('#trR', '8'); pg.click('#trAddSet'); pg.wait_for_timeout(300)
    assert pg.locator('#trList .pr-badge').count() == 0          # 前より軽いので印なし
    pg.fill('#trW', '80'); pg.fill('#trR', '8'); pg.click('#trAddSet'); pg.wait_for_timeout(300)
    assert pg.locator('#trList .pr-badge').count() == 1
    assert 'personal best' in pg.inner_text('#toastMsg').lower()
    pg.evaluate("showTab('record')"); pg.wait_for_timeout(900)
    assert pg.inner_text('#stPicker button.on') == 'Bench'
    assert pg.evaluate("Chart.getChart('stChart').data.datasets[0].data.length") == 5
    assert '101.3' in pg.inner_text('#stSum')                   # 80kg×8 → 101.3kg

@test
def strength_panel_is_empty_without_history(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('record')"); pg.wait_for_timeout(600)
    assert not pg.is_visible('#stWrap') and pg.inner_text('#stNote') != ''

@test
def expenditure_estimate_from_logs(b, errs):
    pg0 = open_app(b, errs=errs); ds = [days_ago(pg0, n) for n in range(28, 0, -1)]; pg0.close()
    # 28日で 80.0 → 78.65kg（1日 −0.05kg）、毎日 2,400kcal → 消費は 2,400 + 0.05×7,700 = 2,785
    weights = {d: round(80 - 0.05 * i, 2) for i, d in enumerate(ds)}
    foods = {d: [{"id": f"f{i}", "name": "x", "kcal": 2400, "cat": "m1"}] for i, d in enumerate(ds)}
    bmr = {"sex": "male", "age": 35, "height": 172, "weight": 80, "formula": "mifflin", "activity": "1.55", "deficit": 500, "dir": "minus", "bmr": 1700, "tdee": 2900, "targetIntake": 2400}
    pg = open_app(b, dict(BASE, weights=weights, foods=foods, bmr=bmr), lang='en', errs=errs)
    e = pg.evaluate("estimateExpenditure()")
    assert e['ok'] and abs(e['tdee'] - 2785) <= 15 and abs(e['perWeek'] + 0.35) < 0.02, e
    pg.evaluate("showTab('eval')"); pg.wait_for_timeout(300)
    assert not pg.is_visible('#eeBody') and '2,7' in pg.inner_text('#eeMeta') and 'vs formula' in pg.inner_text('#eeMeta')  # 1行の要約
    pg.click('#foldEe > summary'); txt = pg.inner_text('#eeBody')
    assert 'Formula value' in txt and '2,900' in txt and 'Target 2,2' in txt, txt

@test
def expenditure_estimate_needs_enough_data(b, errs):
    pg0 = open_app(b, errs=errs); ds = [days_ago(pg0, n) for n in range(5, 0, -1)]; pg0.close()
    pg = open_app(b, dict(BASE, weights={d: 80 for d in ds}, foods={d: [{"id": d, "name": "x", "kcal": 2400, "cat": "m1"}] for d in ds}), lang='en', errs=errs)
    assert not pg.evaluate("estimateExpenditure().ok")
    pg.evaluate("showTab('eval')"); pg.wait_for_timeout(300)
    assert 'Not enough data' in pg.inner_text('#eeMeta')
    pg.click('#foldEe > summary')
    assert 'Not enough data' in pg.inner_text('#eeBody') and 'weight 5 days' in pg.inner_text('#eeBody')

@test
def coach_payload_keeps_today_separate(b, errs):
    pg0 = open_app(b, errs=errs); y = days_ago(pg0, 1); t0 = today(pg0); pg0.close()
    foods = {y: [{"id": "a", "name": "x", "kcal": 2400, "cat": "m1"}], t0: [{"id": "b", "name": "y", "kcal": 600, "cat": "m1"}]}
    pg = open_app(b, dict(BASE, foods=foods), errs=errs)
    p_ = pg.evaluate("coachPayload()")
    assert [r['date'] for r in p_['dailyLast28days']] == [y], p_['dailyLast28days']
    assert p_['todaySoFar']['kcal'] == 600 and p_['todaySoFar']['dayInProgress'] is True
    for lang in ['ja', 'th', 'en']:
        assert 'todaySoFar' in pg.evaluate(f"MSG.{lang}.coachPrompt('{{}}', 'x', 'y')"), lang

@test
def restore_backup_from_first_screen(b, errs):
    pg0 = open_app(b, errs=errs); d = today(pg0)
    pg0.evaluate("state.weights[todayStr()]=77.7; addFoodItem({name:'x', kcal:321, cat:'m1'})")
    backup = pg0.evaluate("backupJSON()"); pg0.close()
    # 1) ファイルから
    pg = open_app(b, state=None, errs=errs)
    assert pg.is_visible('#onboard') and pg.is_visible('#obRestoreFile')
    pg.on('dialog', lambda dlg: (_ for _ in ()).throw(AssertionError('no confirm expected on an empty app')))
    pg.set_input_files('#importFile', {'name': 'kilobolt-backup.json', 'mimeType': 'application/json', 'buffer': backup.encode()})
    pg.wait_for_timeout(600)
    assert not pg.is_visible('#onboard')
    st = stored(pg); assert st['weights'][d] == 77.7 and st['foods'][d][0]['kcal'] == 321 and st['onboarded'] is True
    pg.close()
    # 2) 貼り付けたテキストから。壊れたテキストでは案内を閉じない
    pg = open_app(b, state=None, errs=errs)
    pg.click('#obRestoreText'); pg.fill('#obRestoreTx', '{broken'); pg.click('#obRestoreDo'); pg.wait_for_timeout(300)
    assert pg.is_visible('#onboard')
    pg.fill('#obRestoreTx', backup); pg.click('#obRestoreDo'); pg.wait_for_timeout(600)
    assert not pg.is_visible('#onboard') and stored(pg)['weights'][d] == 77.7

@test
def record_shows_one_trend_chart_at_a_time(b, errs):
    pg0 = open_app(b, errs=errs); d1, d2 = days_ago(pg0, 1), days_ago(pg0, 8); pg0.close()
    st = dict(BASE, foods={d1: [{"id": "a", "name": "x", "kcal": 2300, "cat": "m1"}]},
              training={d: [{"id": d, "part": "chest", "ex": "Bench", "w": 80, "r": 8}] for d in (d1, d2)})
    pg = open_app(b, st, lang='en', errs=errs)
    pg.evaluate("showTab('record')"); pg.wait_for_timeout(900)
    vis = lambda: [pg.is_visible(f'#{c}') for c in ('kcalChart', 'pvChart', 'stChart')]
    assert vis() == [True, False, False], vis()
    pg.click('#trendSeg button[data-trend="str"]'); pg.wait_for_timeout(500)
    assert vis() == [False, False, True] and pg.evaluate("Chart.getChart('stChart').width") > 100
    pg.click('#trendSeg button[data-trend="vol"]'); pg.wait_for_timeout(500)
    assert vis() == [False, True, False] and pg.evaluate("Chart.getChart('pvChart').width") > 100
    pg.reload(); pg.wait_for_timeout(600); pg.evaluate("showTab('record')"); pg.wait_for_timeout(600)
    assert vis() == [False, True, False]            # 選んだグラフを覚えている

@test
def weekly_review_rows_open_and_stay_open(b, errs):
    pg0 = open_app(b, errs=errs); ds = [days_ago(pg0, n) for n in range(10, 0, -1)]; pg0.close()
    st = dict(BASE, weights={d: 80 for d in ds}, foods={d: [{"id": d, "name": "x", "kcal": 2400, "cat": "m1", "p": 150}] for d in ds})
    pg = open_app(b, st, lang='en', errs=errs)
    pg.evaluate("showTab('eval')"); pg.wait_for_timeout(400)
    pg.evaluate("rvWeek = addDays(weekStartOf(todayStr()), -7); renderReview()")   # 先週で確かめる（週の初日は、今週に確定した日がまだ無い）
    assert pg.locator('#rvBody details.rv-fold').count() >= 3
    food = '#rvBody details.rv-fold[data-k="food"]'
    assert 'kcal' in pg.inner_text(food + ' summary') and not pg.is_visible(food + ' .stat-list')
    pg.click(food + ' summary'); assert pg.is_visible(food + ' .stat-list')
    pg.evaluate("renderEval()"); pg.wait_for_timeout(200)
    assert pg.is_visible(food + ' .stat-list')        # 描き直しても閉じない
    assert pg.is_visible('#rvBody .rv-list')          # 成果と改善点は常に見える

@test
def launch_animation_shows_then_leaves(b, errs):
    pg = b.new_page(viewport={'width': 412, 'height': 915}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{URL}?lang=en'); pg.wait_for_timeout(250)
    assert pg.is_visible('#launch') and pg.locator('#launch .l-mark path, #launch .l-mark polygon').count() == 3
    assert pg.evaluate("getComputedStyle(document.getElementById('launch')).backgroundColor") == 'rgb(212, 242, 90)'
    assert pg.locator('#launch .l-wm').count() == 1    # アプリ名も出す
    pg.evaluate("document.getAnimations().forEach(a => { a.pause(); a.currentTime = 1900; })")   # 完成した瞬間
    assert pg.evaluate("getComputedStyle(document.querySelector('#launch .l-zoom')).animationDelay") == '2.66s'   # 完成したロゴを少し見せてから切り替える
    w, h = pg.evaluate("(() => { const r = document.querySelector('#launch .l-right').getBoundingClientRect(); return [r.width, r.height]; })()")
    assert abs(w / h - 50 / 89.44) < 0.02, (w, h)      # 右半分が正円の弧になっている（細く縦長にならない）
    pg.evaluate("document.getAnimations().forEach(a => a.play())")
    pg2 = b.new_page(viewport={'width': 412, 'height': 915}); pg2.goto(f'{URL}?lang=en'); pg2.wait_for_timeout(300)
    pg2.mouse.click(200, 400); pg2.wait_for_timeout(100); assert pg2.locator('#launch').count() == 0   # 触れると飛ばせる
    pg.wait_for_timeout(4000)
    assert pg.locator('#launch').count() == 0          # 終わったら要素ごと消える

@test
def goal_picker_shows_one_and_slides(b, errs):
    bmr = {"sex": "male", "age": 35, "height": 172, "weight": 80, "formula": "mifflin", "activity": "1.55", "deficit": 500, "dir": "minus", "bmr": 1700, "tdee": 2700, "targetIntake": 2200}
    pg = open_app(b, dict(BASE, bmr=bmr, goalType='cut'), lang='en', errs=errs)
    pg.evaluate("showTab('settings'); $('foldGoal').open = true"); pg.wait_for_timeout(400)
    box = pg.evaluate("(() => { const t = $('goalType').getBoundingClientRect(); return [...document.querySelectorAll('#goalType button')].map(b => { const r = b.getBoundingClientRect(); return r.left >= t.left - 1 && r.right <= t.right + 1; }); })()")
    assert box == [True, False, False, False], box            # 枠の中に見えるのは1つだけ
    pg.click('#goalNext'); pg.wait_for_timeout(700)
    assert stored(pg)['goalType'] == 'contest' and pg.evaluate("document.querySelectorAll('#goalDots i.on').length") == 1
    pg.evaluate("(() => { const t = $('goalType'); t.scrollTo({ left: t.clientWidth * 3 }); })()"); pg.wait_for_timeout(900)   # 指でスライドしたのと同じ
    assert stored(pg)['goalType'] == 'bulk' and pg.is_disabled('#goalNext')
    pg.reload(); pg.wait_for_timeout(500); pg.evaluate("showTab('settings'); $('foldGoal').open = true"); pg.wait_for_timeout(400)
    assert pg.evaluate("Math.round($('goalType').scrollLeft / $('goalType').clientWidth)") == 3   # 開き直すと選んだ目的の位置

@test
def record_calendar_fills_weeks_across_months(b, errs):
    # 2026年7月は水曜始まり。前の月の3日（日〜火）と、最後の週の8月1日が薄く出る
    foods = {"2026-06-30": [{"id": "a", "name": "x", "kcal": 3000, "cat": "m1"}], "2026-07-01": [{"id": "b", "name": "y", "kcal": 2000, "cat": "m1"}]}
    pg = open_app(b, dict(BASE, foods=foods), lang='en', errs=errs)
    pg.evaluate("calMonth = '2026-07'; recSel = '2026-07-01'; showTab('record')"); pg.wait_for_timeout(500)
    dates = pg.evaluate("[...document.querySelectorAll('#calGrid button[data-date]')].map(b => b.dataset.date)")
    assert dates[0] == '2026-06-28' and dates[-1] == '2026-08-01' and len(dates) % 7 == 0, (dates[0], dates[-1], len(dates))
    out = pg.evaluate("[...document.querySelectorAll('#calGrid button.out')].map(b => b.dataset.date)")
    assert out == ['2026-06-28', '2026-06-29', '2026-06-30', '2026-08-01'], out
    assert '3,000' in pg.inner_text('#calGrid button[data-date="2026-06-30"]')      # 前の月の日も記録が見える
    assert '2,000' in pg.inner_text('#recStats') and '2,500' not in pg.inner_text('#recStats')  # 月の平均には入れない
    pg.click('#calGrid button[data-date="2026-06-30"]'); pg.wait_for_timeout(300)
    assert '3,000' in pg.inner_text('#recDay')                                      # 押すとその日の詳細

@test
def trend_switch_can_be_dragged(b, errs):
    pg = open_app(b, lang='en', errs=errs)
    pg.evaluate("showTab('record')"); pg.wait_for_timeout(400)
    pg.evaluate("document.getElementById('trendSeg').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
    box = pg.locator('#trendSeg').bounding_box(); y = box['y'] + box['height'] / 2
    pg.mouse.move(box['x'] + box['width'] / 6, y); pg.mouse.down()
    pg.mouse.move(box['x'] + box['width'] / 2, y, steps=5); pg.mouse.move(box['x'] + box['width'] * 5 / 6, y, steps=5); pg.mouse.up(); pg.wait_for_timeout(500)
    assert pg.is_visible('#stWrap') or pg.inner_text('#trendSeg button.on') == 'Strength'
    assert pg.evaluate("trendSel") == 'str' and pg.evaluate("localStorage.getItem('kb-trend')") == 'str'

@test
def stopwatch_fullscreen_labels_and_fixed_width(b, errs):
    pg = open_app(b, lang='th', errs=errs)
    pg.evaluate("showTab('train'); openStopwatch()"); pg.wait_for_timeout(300)
    assert pg.inner_text('#swReset') == 'Reset' and pg.inner_text('#swStart') == 'Start'
    pg.click('#swStart'); pg.wait_for_timeout(200); assert pg.inner_text('#swStart') == 'Stop'
    assert pg.locator('#swDisplay svg').count() > 0     # 全画面は7セグ
    pg.evaluate("sw={acc:59000,start:Date.now()}; swTick()")
    ws = set()
    for _ in range(4):
        ws.add(round(pg.evaluate("document.getElementById('swMini').getBoundingClientRect().width"), 1)); pg.wait_for_timeout(500)
    assert pg.locator('#swMini svg').count() == 0 and len(ws) == 1, ws

@test
def record_tab_draws_charts(b, errs):
    pg0 = open_app(b, errs=errs); d1, d2 = days_ago(pg0, 1), days_ago(pg0, 2); pg0.close()
    st = dict(BASE, foods={d1: [{"id": "a", "name": "x", "kcal": 2300, "cat": "m1"}]},
              training={d2: [{"id": "t", "part": "chest", "ex": "ベンチ", "w": 80, "r": 8}]})
    pg = open_app(b, st, errs=errs)
    pg.evaluate("showTab('record')"); pg.wait_for_timeout(1200)
    assert pg.evaluate("!!Chart.getChart('kcalChart') && !!Chart.getChart('pvChart')")
    ids = pg.evaluate("[...document.querySelector('#tab-record .body').children].map(e=>e.id)")
    assert 'recDay' in ids

@test
def accent_color_can_be_changed_and_is_remembered(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('settings'); document.getElementById('foldOther').open = true; document.querySelectorAll('#foldOther details').forEach(d => d.open = true)")
    assert pg.locator('#accentPick button').count() == 5
    pg.click('#accentPick button[data-c="#5AF2B6"]'); pg.wait_for_timeout(200)
    assert pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--volt').trim()") == '#5AF2B6'
    pg.reload(); pg.wait_for_timeout(500)
    assert pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--volt').trim()") == '#5AF2B6'

@test
def fonts_are_bundled_and_nothing_is_loaded_from_outside(b, errs):
    pg = b.new_page(viewport={'width': 412, 'height': 915}); pg.on('pageerror', lambda e: errs.append(str(e)))
    urls = []; pg.on('request', lambda r: urls.append(r.url))
    pg.goto(f'{URL}?lang=ja&splash=0'); pg.wait_for_timeout(800)
    outside = [u for u in urls if u.startswith('http')]
    assert not outside, outside                           # 起動時に外部へ通信しない（Google Fonts も使わない）
    for fam, txt in [("800 40px 'Saira Extra Condensed'", '2,450'), ("700 16px 'M PLUS 1p'", '今日の食事'), ("500 16px 'IBM Plex Sans Thai'", 'อาหาร')]:
        assert pg.evaluate(f"document.fonts.load({json.dumps(fam)}, {json.dumps(txt)}).then(f => f.length > 0)"), fam

@test
def focused_fields_are_lifted_clear_of_the_keyboard_before_it_appears(b, errs):
    # スマホ（指で触る端末）として開く。キーボードは出ないが、出る前に欄が上がっていることを確かめる
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, has_touch=True, is_mobile=True)
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{URL}?lang=ja')
    pg.evaluate(f"localStorage.clear(); localStorage.setItem('kb-legal-consent', JSON.stringify({{v: 99}})); localStorage.setItem('genryo-app-v1', {json.dumps(json.dumps(BASE))}); localStorage.setItem('genryo-dial-learned2','1')")
    pg.reload(); pg.wait_for_timeout(600)
    limit = 915 - round(915 * 0.48) - 14
    def bottom(sel): return pg.evaluate(f"document.querySelector('{sel}').getBoundingClientRect().bottom")
    # トレーニングの種目・重量・回数（画面の下のほうにある欄）
    pg.evaluate("showTab('train')"); pg.click('#trOpen'); pg.wait_for_timeout(600)
    for sel in ('#trEx', '#trW', '#trR'):
        pg.evaluate(f"window.scrollTo(0, 0); document.activeElement.blur(); document.querySelector('{sel}').focus()")
        assert bottom(sel) <= limit + 1, (sel, bottom(sel), limit)   # 触れた直後（待たずに）すでに上がっている
        assert pg.evaluate(f"document.querySelector('{sel}').getBoundingClientRect().top") >= 60, sel
    # 食品を追加するシートの中の欄
    pg.evaluate("document.activeElement.blur(); showTab('food')"); pg.wait_for_timeout(300)
    pg.click('#fOpen'); pg.wait_for_timeout(500)
    for sel in ('#fName', '#fKcal', '#fP'):
        pg.evaluate(f"document.activeElement.blur(); document.querySelector('{sel}').focus()")
        assert bottom(sel) <= limit + 1, (sel, bottom(sel), limit)
    ctx.close()

@test
def weekly_review_puts_body_food_and_training_in_one_week(b, errs):
    pg0 = open_app(b, errs=errs)
    mon = pg0.evaluate("weekStartOf(todayStr())"); D = lambda n: pg0.evaluate(f"addDays('{mon}', {n})")
    last, prev = [D(n) for n in range(-7, 0)], [D(n) for n in range(-14, -7)]; pg0.close()
    assert __import__('datetime').date.fromisoformat(mon).weekday() == 0, mon
    # 前々週 平均80.0kg → 先週 平均79.4kg（−0.75%）。先週は毎日2,200kcal・P160g。ベンチは 100kg×8 → 100kg×7
    weights = {**{d: 80.0 for d in prev}, **{d: 79.4 for d in last}}
    foods = {d: [{"id": "f" + d, "name": "x", "kcal": 2200, "cat": "m1", "p": 160, "f": 60, "c": 250}] for d in last}
    tr = lambda d, r: {d: [{"id": d + str(i), "part": "chest", "ex": "Bench", "w": 100, "r": r} for i in range(3)]}
    bmr = {"sex": "male", "age": 35, "height": 172, "weight": 80, "formula": "mifflin", "activity": "1.55", "deficit": 500, "dir": "minus", "bmr": 1700, "tdee": 2700, "targetIntake": 2200}
    pg = open_app(b, dict(BASE, weights=weights, foods=foods, training={**tr(prev[0], 8), **tr(last[0], 7)}, bmr=bmr, goalType='cut'), lang='en', errs=errs)
    r = pg.evaluate(f"weekReview('{last[0]}')")
    assert abs(r['body']['avg'] - 79.4) < 0.01 and abs(r['pct'] + 0.75) < 0.01 and r['pace'] == 'ok', r['body']
    assert r['food']['kcal'] == 2200 and r['food']['inRange'] == 7 and abs(r['perKg'] - 160 / 79.4) < 0.01, r['food']
    lift = r['lifts'][0]
    assert r['trDays'] == 1 and r['sets'] == {'chest': 3} and lift['same'] == {'w': 100, 'a': 8, 'b': 7}, r['lifts']
    assert abs(lift['pct'] - ((100 * (1 + 7 / 30)) / (100 * (1 + 8 / 30)) - 1) * 100) < 0.01, lift
    pg.evaluate("showTab('eval')"); pg.wait_for_timeout(300)
    assert 'in progress' in pg.inner_text('#rvRange') and pg.is_disabled('#rvNext')
    assert 'once the week is complete' in pg.inner_text('#rvBody')   # 進行中の週は判定しない
    pg.click('#rvPrev'); txt = pg.inner_text('#rvBody')
    assert '79.4' in txt and 'On pace' in txt and '2,200' in txt and '100 kg: 8 → 7 reps' in txt and 'Slightly down' in txt, txt
    pg.click('#rvPrev'); txt = pg.inner_text('#rvBody')                # 食事の記録がない週は平均を出さない
    assert 'Not enough data' in txt and pg.is_disabled('#rvPrev'), txt

@test
def weight_chart_shows_seven_day_average(b, errs):
    pg0 = open_app(b, errs=errs); ds = [days_ago(pg0, n) for n in range(9, -1, -1)]; pg0.close()
    pg = open_app(b, dict(BASE, weights={d: 80 - 0.1 * i for i, d in enumerate(ds)}), lang='en', errs=errs)
    pg.evaluate("showTab('weight')"); pg.wait_for_timeout(600)
    sets = pg.evaluate("chart.data.datasets.map(d => ({ label: d.label, last: d.data[d.data.length - 1] }))")
    assert sets[1]['label'] == '7-day average' and abs(sets[1]['last'] - 79.4) < 0.01 and abs(sets[0]['last'] - 79.1) < 0.01, sets
    pg2 = open_app(b, dict(BASE, weights={ds[-1]: 80}), lang='en', errs=errs)   # 記録が少ないうちは平均線を出さない
    pg2.evaluate("showTab('weight')"); pg2.wait_for_timeout(600)
    assert pg2.evaluate("chart.data.datasets.length") == 1

@test
def maintain_phase_uses_maintenance_calories(b, errs):
    bmr = {"sex": "male", "age": 35, "height": 172, "weight": 80, "formula": "mifflin", "activity": "1.55", "deficit": 500, "dir": "minus", "bmr": 1700, "tdee": 2700, "targetIntake": 2200}
    pg = open_app(b, dict(BASE, bmr=bmr, goalType='cut'), lang='en', errs=errs)
    pg.evaluate("document.querySelector('#goalType button[data-g=\"maintain\"]').click()"); pg.wait_for_timeout(200)
    s = stored(pg)
    assert s['goalType'] == 'maintain' and s['bmr']['dir'] == 'keep' and s['bmr']['targetIntake'] == 2700 and s['bmr']['deficit'] == 500, s['bmr']
    assert pg.evaluate("getComputedStyle(document.getElementById('bDeficit')).display") == 'none'
    assert 'maintenance' in pg.evaluate("document.getElementById('bHeroSub').textContent")
    pg.evaluate("document.querySelector('#goalType button[data-g=\"cut\"]').click()"); pg.wait_for_timeout(200)
    s = stored(pg)                                                    # 減量に戻すと、元の引く量で計算し直す
    assert s['bmr']['dir'] == 'minus' and s['bmr']['targetIntake'] == 2200, s['bmr']
    pg.reload(); pg.wait_for_timeout(500)
    assert stored(pg)['goalType'] == 'cut'
    # 週間レビュー：維持は±0.5%以内なら「安定」、外れたら「変動あり」
    pg0 = open_app(b, errs=errs); mon = pg0.evaluate("weekStartOf(todayStr())")
    last = [pg0.evaluate(f"addDays('{mon}', {n})") for n in range(-7, 0)]; prev = [pg0.evaluate(f"addDays('{mon}', {n})") for n in range(-14, -7)]; pg0.close()
    for w, want in ((79.8, 'ok'), (79.0, 'drift')):
        pg2 = open_app(b, dict(BASE, weights={**{d: 80.0 for d in prev}, **{d: w for d in last}}, goalType='maintain'), lang='en', errs=errs)
        r = pg2.evaluate(f"weekReview('{last[0]}')")
        assert r['pace'] == want, (w, r['pace'], r['pct'])
        pg2.close()

@test
def every_tab_and_language_renders_without_errors(b, errs):
    for lang in ['ja', 'th', 'en']:
        pg = open_app(b, lang=lang, errs=errs)
        assert pg.title() == 'Kilobolt'
        for tab in ['food', 'weight', 'train', 'record', 'eval', 'settings']:
            pg.evaluate(f"showTab('{tab}')"); pg.wait_for_timeout(250)
        pg.close()

@test
def message_keys_exist_in_all_languages(b, errs):
    pg = open_app(b, errs=errs)
    miss = pg.evaluate("""(() => { const out = {};
      for (const l of ['th','en']) out[l] = Object.keys(MSG.ja).filter(k => !(k in MSG[l]));
      out.staticTh = Object.keys(STATIC_EN).filter(k => !(k in STATIC_TH));
      const used = [...document.querySelectorAll('[data-i18n]')].map(e => e.dataset.i18n);
      out.staticEn = [...new Set(used)].filter(k => !(k in STATIC_EN)); return out; })()""")
    assert all(len(v) == 0 for v in miss.values()), miss

@test
def google_backup_is_only_offered_inside_the_android_app(b, errs):
    # Web 版：Google の入口は出さない
    pg = open_app(b, state=None, errs=errs)
    assert pg.is_visible('#obRestoreFile') and pg.locator('#obRestoreGoogle').count() == 0
    pg.close()
    pg = open_app(b, errs=errs); pg.evaluate("renderSettings()")
    assert pg.evaluate("$('gdBox').hidden") is True
    # アプリ内（プラグインあり）を模して：バックアップ → 復元が Drive のアプリ専用フォルダを通ること
    pg.evaluate(r"""() => {
      const drive = { file: null, calls: [] }; window.__drive = drive;
      window.Capacitor = { isNativePlatform: () => true, Plugins: { SocialLogin: {
        initialize: async (o) => { drive.init = o; },
        login: async (o) => { drive.login = o; return { result: { accessToken: { token: 'tok' }, profile: { email: 'me@example.com' } } }; },
        logout: async () => {} } } };
      window.fetch = async (url, opt = {}) => {
        drive.calls.push([opt.method || 'GET', String(url), (opt.headers || {}).Authorization]);
        const ok = (body) => ({ ok: true, status: 200, json: async () => body, text: async () => body });
        if (/upload\/drive/.test(url)) { drive.file = opt.method === 'PATCH' ? opt.body : opt.body.split('\r\n\r\n')[2].split('\r\n--')[0]; return ok({ id: 'f1' }); }
        if (/alt=media/.test(url)) return ok(drive.file);
        return ok({ files: drive.file ? [{ id: 'f1', modifiedTime: '2026-01-01T00:00:00Z' }] : [] });
      };
    }""")
    pg.evaluate("state.weights[todayStr()]=81.2; saveState(); renderSettings()")
    assert pg.evaluate("$('gdBox').hidden") is False
    pg.evaluate("gdBackup()"); pg.wait_for_function("window.__drive.file && !gdBusy")
    d = pg.evaluate("window.__drive")
    assert d['init']['google']['webClientId'].endswith('.apps.googleusercontent.com')
    assert d['login']['options']['scopes'] == ['https://www.googleapis.com/auth/drive.appdata']
    assert all(c[2] == 'Bearer tok' for c in d['calls']) and 'appDataFolder' in d['calls'][0][1]
    assert '81.2' in d['file'] and isinstance(json.loads(d['file']), dict)
    assert 'me@example.com' in pg.inner_text('#gdStatus') and pg.evaluate("!$('gdUnlink').hidden")
    pg.evaluate("gdBackup()"); pg.wait_for_function("window.__drive.calls.some(c => c[0] === 'PATCH') && !gdBusy")
    pg.on('dialog', lambda dlg: dlg.accept())
    pg.evaluate("state.weights[todayStr()]=99; saveState(); gdRestore()")
    pg.wait_for_function("state.weights[todayStr()] === 81.2")
    pg.close()

@test
def favorites_can_be_added_several_at_once(b, errs):
    pg = open_app(b, errs=errs); d = today(pg)
    pg.evaluate("state.favorites=[{id:'a',name:'Rice',kcal:300,p:5,f:1,c:60},{id:'b',name:'Egg',kcal:80,p:6,f:5,c:1},{id:'c',name:'Whey',kcal:120,p:24,f:1,c:3}]; saveState(); renderFavorites()")
    pg.click('#fOpen'); pg.click('#favOpen'); pg.wait_for_selector('#favList .fav-add')
    assert pg.is_disabled('#favAddSel')
    pg.click('#favList li:nth-child(1) .fav-add'); pg.click('#favList li:nth-child(3) .fav-add')
    assert stored(pg)['foods'].get(d, []) == []          # 選んだだけでは記録しない
    assert '2' in pg.inner_text('#favAddSel') and '420' in pg.inner_text('#favAddSel')
    pg.click('#favList li:nth-child(3) .fav-add'); assert '300' in pg.inner_text('#favAddSel')   # もう一度押すと外れる
    pg.click('#favList li:nth-child(2) .fav-add'); pg.click('#favAddSel')
    pg.wait_for_function("document.getElementById('favSheet').hidden")
    assert sorted(f['name'] for f in stored(pg)['foods'][d]) == ['Egg', 'Rice']
    pg.close()

@test
def tutorial_ends_with_a_ready_screen_then_moves_into_the_app(b, errs):
    pg = open_app(b, state=None, lang='en', errs=errs)
    pg.evaluate("ob.step = OB_STEPS.length - 1; renderOnboarding()")
    assert pg.inner_text('#obTitle') == 'Let’s get started!' and pg.is_hidden('#obSkip')
    pg.click('#obNext'); assert pg.locator('.ob-wipe').count() == 1
    pg.wait_for_function("document.getElementById('onboard').hidden && !document.querySelector('.ob-wipe')")
    assert stored(pg)['onboarded'] is True and pg.is_visible('#tab-food')
    pg.close()

@test
def timer_shows_hundredths_follows_to_other_tabs_and_reset_returns(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('train',{noAnim:true}); swAutoStart()")
    assert pg.is_hidden('#hdrTimer')                       # トレーニング画面では上部に出さない
    pg.evaluate("showTab('food',{noAnim:true})"); pg.wait_for_timeout(1200)
    assert pg.is_visible('#hdrTimer') and pg.inner_text('#hdrTimerTx').replace('\n', '') == '0:01'
    pg.click('#hdrTimer'); pg.wait_for_timeout(700)        # 小型タイマーから全画面へ
    assert pg.is_visible('#swFull') and pg.locator('#swDisplay .sg-small svg').count() == 3   # 「.」＋2桁＝100分の1秒
    a = pg.inner_html('#swDisplay .sg-small'); pg.wait_for_timeout(120); assert pg.inner_html('#swDisplay .sg-small') != a
    pg.click('#swReset'); pg.wait_for_timeout(900)         # リセットしたら前の画面へ戻る
    assert pg.is_hidden('#swFull') and pg.is_hidden('#hdrTimer') and pg.evaluate("swElapsed()") == 0 and pg.evaluate("currentTab") == 'food'
    pg.close()

@test
def landscape_puts_the_dial_on_the_right_and_swipes_vertically(b, errs):
    pg = open_app(b, errs=errs); pg.set_viewport_size({'width': 844, 'height': 390}); pg.wait_for_timeout(300)
    r = pg.evaluate("(()=>{const r=document.getElementById('dialKnob').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
    assert r[0] > 844 - 80 and abs(r[1] - 195) < 4          # 右端の中央
    assert pg.evaluate("document.documentElement.scrollWidth") <= 844
    assert pg.evaluate("document.querySelector('main').getBoundingClientRect().left") == 0     # 左右の余白なし
    pg.mouse.move(r[0], r[1]); pg.mouse.down(); pg.wait_for_timeout(350)
    for k in range(1, 11): pg.mouse.move(r[0], r[1] - 92 * k / 10); pg.wait_for_timeout(20)   # 上へ送る＝下にある次の機能が来る（縦画面で左へ動かすのと同じ）
    pg.mouse.up(); pg.wait_for_timeout(900)
    assert pg.evaluate("currentTab") == 'train'
    pg.evaluate("setDialOpen(true)"); pg.wait_for_timeout(500)                                  # 並びは上が食事、下へ順に
    ys = pg.evaluate("['food','weight','train','record'].map(k => { const r = document.querySelector(`.dial-item[data-tab=\"${k}\"]`).getBoundingClientRect(); return r.top + r.height / 2; })")
    assert ys == sorted(ys) and ys[0] < ys[3]
    pg.close()

@test
def coach_refresh_button_sits_above_the_comment(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("state.coach={text:'よく続いています。',at:new Date().toISOString()}; saveState(); showTab('eval',{noAnim:true})")
    pg.click('#coachRun'); pg.wait_for_selector('#coachRefresh')
    assert pg.evaluate("document.getElementById('coachOut').firstElementChild.contains(document.getElementById('coachRefresh'))")
    pg.close()

@test
def favorites_can_be_edited_added_and_deleted_from_settings(b, errs):
    pg = open_app(b, lang='en', errs=errs); d = today(pg)
    pg.evaluate("state.favorites=[{id:'a',name:'Rice',kcal:300,p:5,f:1,c:60,cat:'m1'},{id:'b',name:'Egg',kcal:80,p:6,f:5,c:1,cat:'m1'}]; state.foods[todayStr()]=[{id:'x',name:'Rice',kcal:300,cat:'m1',p:5,f:1,c:60}]; saveState(); showTab('settings',{noAnim:true})")
    pg.click('#foldFav summary'); assert pg.inner_text('#favManage h2, #foldFav h2') == 'Favorite foods'
    assert pg.locator('#favMngList button').count() == 2
    pg.click('#favMngList li:nth-child(1) button'); pg.wait_for_selector('#favEditSheet.open')
    assert pg.input_value('#feName') == 'Rice' and pg.input_value('#feKcal') == '300'
    pg.fill('#feKcal', ''); pg.click('#feSave'); assert pg.inner_text('#feKcalErr') != ''          # 空のままでは保存しない
    pg.fill('#feName', 'Rice 250g'); pg.fill('#feKcal', '390'); pg.fill('#feC', '93'); pg.click('#feSave')
    pg.wait_for_function("document.getElementById('favEditSheet').hidden")
    st = stored(pg); f = st['favorites'][0]
    assert (f['id'], f['name'], f['kcal'], f['c'], f['p']) == ('a', 'Rice 250g', 390, 93, 5)
    assert st['foods'][d][0]['kcal'] == 300                                                          # 記録済みの食事は変えない
    pg.click('#favMngAdd'); pg.wait_for_selector('#favEditSheet.open'); assert pg.is_hidden('#feDelete')
    pg.fill('#feName', 'Whey'); pg.fill('#feKcal', '120'); pg.click('#feSave'); pg.wait_for_function("document.getElementById('favEditSheet').hidden")
    assert [x['name'] for x in stored(pg)['favorites']] == ['Rice 250g', 'Egg', 'Whey']
    pg.once('dialog', lambda dlg: dlg.accept())
    pg.click('#favMngList li:nth-child(2) button'); pg.wait_for_selector('#favEditSheet.open'); pg.click('#feDelete')
    pg.wait_for_function("document.getElementById('favEditSheet').hidden")
    assert [x['name'] for x in stored(pg)['favorites']] == ['Rice 250g', 'Whey'] and pg.locator('#favMngList button').count() == 2
    pg.reload(); pg.wait_for_timeout(500); assert [x['name'] for x in stored(pg)['favorites']] == ['Rice 250g', 'Whey']   # 追加したものも読み込み直して残る
    pg.close()

@test
def finishing_training_resets_the_timer(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("showTab('train',{noAnim:true})"); pg.click('#trOpen'); pg.evaluate("swAutoStart()"); pg.wait_for_timeout(300)
    assert pg.evaluate("swElapsed()") > 0
    pg.click('#trEnd'); pg.wait_for_timeout(200)
    assert pg.evaluate("swElapsed()") == 0 and pg.evaluate("sw.start") is None and pg.is_hidden('#hdrTimer')
    pg.close()

@test
def header_stays_on_top_while_scrolling_and_is_thin_in_landscape(b, errs):
    pg = open_app(b, errs=errs); pg.set_viewport_size({'width': 412, 'height': 600})
    pg.evaluate("showTab('record',{noAnim:true})"); pg.wait_for_timeout(400)
    pg.evaluate("window.scrollTo(0, 500)"); pg.wait_for_timeout(200)
    assert pg.evaluate("scrollY") > 200 and pg.evaluate("document.querySelector('header.top').getBoundingClientRect().top") == 0
    assert pg.evaluate("document.elementFromPoint(390, 30).closest('#hdrSettings') !== null")     # 歯車は押せるまま
    pg.set_viewport_size({'width': 844, 'height': 390}); pg.wait_for_timeout(200)
    assert pg.evaluate("document.querySelector('header.top').getBoundingClientRect().height") <= 40
    pg.close()

@test
def changing_the_calorie_target_does_not_rewrite_past_days(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("""() => { const y = addDays(todayStr(), -1);
      state.bmr = { sex:'male', age:30, height:175, weight:75, formula:'nihn', activity:'1.55', deficit:500, dir:'minus', bmr:1700, tdee:2500, targetIntake:2000 };
      state.foods[y] = [{ id:'a', name:'x', kcal:2010, cat:'m1' }]; state.foods[todayStr()] = [{ id:'b', name:'y', kcal:500, cat:'m1' }];
      state.targetLog = {}; saveState(); }""")
    assert pg.evaluate("targetOn(addDays(todayStr(), -1))") == 2000
    pg.evaluate("state.bmr.targetIntake = 1500; saveState()")                      # 今日、目標を変える
    assert pg.evaluate("[targetOn(addDays(todayStr(), -1)), targetOn(todayStr()), targetOn(addDays(todayStr(), -40))]") == [2000, 1500, 2000]
    pg.evaluate("recSel = addDays(todayStr(), -1); showTab('record',{noAnim:true}); renderRecDay()")
    assert '2,000' in pg.inner_text('#recDay') and '1,500' not in pg.inner_text('#recDay')    # 昨日は当時の目標のまま
    assert pg.locator('#recDay [data-jump]').count() == 3
    pg.evaluate("recSel = todayStr(); renderRecDay()")
    assert '1,500' in pg.inner_text('#recDay') and pg.locator('#recDay [data-jump]').count() == 0   # 今日は各画面へのボタンを出さない
    pg.reload(); pg.wait_for_timeout(400)
    assert pg.evaluate("targetOn(addDays(todayStr(), -1))") == 2000                # 読み込み直しても残る
    pg.close()

@test
def start_date_sets_the_baseline_and_weight_list_shows_ten(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("""() => { for (let i = 0; i < 30; i++) state.weights[addDays(todayStr(), -i)] = 70 + i * 0.1; saveState(); showTab('weight',{noAnim:true}); }""")
    pg.wait_for_timeout(300)
    assert pg.locator('#weightList li').count() == 10
    assert pg.locator('#weightList li').last.locator('.badge.start').count() == 1 and '72.9' in pg.locator('#weightList li').last.text_content()   # いちばん下は最初の記録
    assert '-2.9' in pg.inner_text('#stChange')
    pg.evaluate("showTab('settings',{noAnim:true})"); pg.click('#foldGoal summary')
    pg.evaluate("d => { document.getElementById('goalStart').value = d; }", pg.evaluate("addDays(todayStr(), -20)")); pg.click('#goalStartSave')
    assert stored(pg)['goalStart'] == pg.evaluate("addDays(todayStr(), -20)")
    pg.evaluate("showTab('weight',{noAnim:true})")
    assert '-2.0' in pg.inner_text('#stChange')                                       # 開始日（20日前＝72.0kg）からの変化
    last = pg.locator('#weightList li').last
    assert pg.locator('#weightList li').count() == 10 and '72.0' in last.text_content() and last.locator('.badge.start').count() == 1
    pg.evaluate("state.goalType='maintain'; saveState(); renderSettings(); renderWeight()")
    assert pg.evaluate("document.getElementById('goalStartBox').hidden") and '-2.9' in pg.inner_text('#stChange')   # 維持では開始日を使わない
    pg.close()

@test
def backup_roundtrip_keeps_data(b, errs):
    pg = open_app(b, errs=errs)
    pg.evaluate("addFoodItem({name:'x', kcal:100, cat:'m1', p:10})")
    pg.evaluate("state.weights[todayStr()]=77.7; state.kcalTol=80; saveState()")
    back = json.loads(pg.evaluate("backupJSON()"))
    norm = pg.evaluate(f"normalize({json.dumps(back)})")
    d = today(pg)
    assert norm['weights'][d] == 77.7 and norm['foods'][d][0]['kcal'] == 100 and norm['kcalTol'] == 80

@test
def usage_events_are_sent_without_record_contents_and_can_be_turned_off(b, errs):
    # Android アプリ（Capacitor）のふりをして、送られるイベントを横取りする
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, locale='ja-JP')
    ctx.add_init_script("""window.__ev = []; window.__en = [];
      window.Capacitor = { isNativePlatform: () => true, Plugins: {
        FirebaseAnalytics: { logEvent: (e) => { window.__ev.push(e); return Promise.resolve(); }, setEnabled: (o) => { window.__en.push(o.enabled); return Promise.resolve(); } },
        FirebaseCrashlytics: { setEnabled: () => Promise.resolve() } } };""")
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{URL}?lang=ja&splash=0')
    pg.evaluate(f"localStorage.clear(); localStorage.setItem('kb-legal-consent', JSON.stringify({{v: 99}})); localStorage.setItem('genryo-app-v1', {json.dumps(json.dumps(BASE))}); localStorage.setItem('genryo-dial-learned2','1')")
    pg.reload(); pg.wait_for_timeout(600)
    assert pg.evaluate("window.__en[0]") is True                    # 日本の端末では最初からオン
    pg.evaluate("addFoodItem({name:'鶏むね肉', kcal:165, cat:'m1'})"); pg.wait_for_timeout(200)
    ev = pg.evaluate("window.__ev")
    assert [e['name'] for e in ev] == ['meal_logged'], ev
    assert '鶏むね肉' not in json.dumps(ev) and '165' not in json.dumps(ev)   # 中身は送らない
    # 設定でオフにすると送らない
    pg.evaluate("showTab('settings')"); pg.wait_for_timeout(200)
    pg.evaluate("document.getElementById('statsOn').click()")
    assert pg.evaluate("window.__en.slice(-1)[0]") is False
    pg.evaluate("addFoodItem({name:'x', kcal:100, cat:'m1'})"); pg.wait_for_timeout(200)
    assert len(pg.evaluate("window.__ev")) == 1
    ctx.close()

@test
def usage_statistics_start_off_in_the_eu(b, errs):
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, locale='de-DE')
    ctx.add_init_script("""window.__en = []; window.Capacitor = { isNativePlatform: () => true, Plugins: {
        FirebaseAnalytics: { logEvent: () => Promise.resolve(), setEnabled: (o) => { window.__en.push(o.enabled); return Promise.resolve(); } } } };""")
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{URL}?lang=en&splash=0'); pg.wait_for_timeout(400)
    assert pg.evaluate("window.__en[0]") is False and pg.evaluate("kbStatsOn()") is False
    ctx.close()

@test
def broken_saved_data_does_not_crash(b, errs):
    bad = {"onboarded": True, "weights": {"x": "y", "2026-01-01": 9999}, "foods": {"2026-01-01": [{"name": "", "kcal": -5}, None]}, "training": "oops", "kcalTol": "abc"}
    pg = open_app(b, bad, errs=errs)
    assert pg.evaluate("Object.keys(state.weights).length") == 0
    assert pg.evaluate("kcalTol()") == 50

@test
def legal_consent_is_required_once_and_links_are_in_settings(b, errs):
    pg = b.new_page(viewport={'width': 412, 'height': 915}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{URL}?lang=en&splash=0'); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(400)
    assert pg.is_visible('#legalGate')
    assert pg.locator('#legalGate a[href*="/legal/terms.html?lang=en"]').count() == 1
    assert pg.is_disabled('#legalGo')                     # チェックするまで進めない
    pg.check('#legalAgree'); pg.click('#legalGo')
    assert pg.locator('#legalGate').count() == 0
    assert pg.evaluate("JSON.parse(localStorage.getItem('kb-legal-consent')).v") >= 1
    pg.reload(); pg.wait_for_timeout(400)
    assert pg.locator('#legalGate').count() == 0          # 2回目以降は出ない
    hrefs = pg.eval_on_selector_all('#legalLinks a', "as => as.map(a => a.getAttribute('href'))")
    assert [h.split('/legal/')[1] for h in hrefs] == ['privacy.html?lang=en', 'terms.html?lang=en', 'health.html?lang=en'], hrefs

@test
def onboarding_rejects_age_under_18(b, errs):
    pg = open_app(b, state=None, errs=errs)
    assert pg.evaluate("LIMIT.ageMin") == 18
    pg.evaluate("for (ob.step = 0; ob.step < 4; ob.step++) { renderOnboarding(); if (document.getElementById('obAge')) break; }")
    pg.fill('#obAge', '17')
    assert pg.evaluate("isNaN(checkNum('obAge', { min: LIMIT.ageMin, max: LIMIT.ageMax, unit: t('uAge'), label: t('lAge'), integer: true }))")
    assert '18' in pg.inner_text('#obAgeErr')
    pg.fill('#obAge', '18')
    assert pg.evaluate("checkNum('obAge', { min: LIMIT.ageMin, max: LIMIT.ageMax, unit: t('uAge'), label: t('lAge'), integer: true })") == 18

def main():
    only = sys.argv[1:]
    failed = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for fn in TESTS:
            if only and fn.__name__ not in only: continue
            errs = []
            try:
                fn(b, errs)
                assert not errs, f'page errors: {errs}'
                print('ok  ', fn.__name__)
            except Exception:
                failed += 1; print('FAIL', fn.__name__); traceback.print_exc(limit=3)
            for c in b.contexts:
                for pg in c.pages: pg.close()
        b.close()
    print(f'\n{len(TESTS) - failed} passed, {failed} failed')
    sys.exit(1 if failed else 0)

if __name__ == '__main__': main()
