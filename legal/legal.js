// Shows one language at a time: ?lang=xx, then the saved choice, then the device language. English is the default.
(function () {
  var langs = ['en', 'ja', 'th'];
  function pick() {
    var q = (location.search.match(/[?&]lang=(\w+)/) || [])[1];
    if (langs.indexOf(q) >= 0) return q;
    try { var s = localStorage.getItem('kb-legal-lang'); if (langs.indexOf(s) >= 0) return s; } catch (e) {}
    var n = (navigator.language || 'en').slice(0, 2).toLowerCase();
    return langs.indexOf(n) >= 0 ? n : 'en';
  }
  function show(l) {
    var arts = document.querySelectorAll('article[lang]'), has = false;
    for (var i = 0; i < arts.length; i++) if (arts[i].lang === l) has = true;
    if (!has) l = 'en';
    for (var j = 0; j < arts.length; j++) arts[j].classList.toggle('on', arts[j].lang === l);
    document.documentElement.lang = l;
    var bs = document.querySelectorAll('nav.lang button');
    for (var k = 0; k < bs.length; k++) bs[k].setAttribute('aria-pressed', String(bs[k].dataset.lang === l));
    var a = document.querySelector('article.on h1'); if (a) document.title = a.textContent + ' | Kilobolt';
    var links = document.querySelectorAll('a[data-doc]');
    for (var m = 0; m < links.length; m++) links[m].href = links[m].dataset.doc + '?lang=' + l;
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('nav.lang button'); if (!b) return;
    try { localStorage.setItem('kb-legal-lang', b.dataset.lang); } catch (er) {}
    show(b.dataset.lang);
  });
  show(pick());
})();
