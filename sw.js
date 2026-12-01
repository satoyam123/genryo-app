/* BURN!! の Service Worker
   ストップウォッチの計測中に、アプリを最小化したときの通知を出すためだけに使う。
   画面やデータのキャッシュはしない（fetch は扱わない）ので、更新は今までどおりすぐ反映される */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
// 通知をタップしたら、開いているアプリに戻る（なければ開く）
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const list = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of list) { if ('focus' in c) return c.focus(); }
    return self.clients.openWindow((e.notification.data && e.notification.data.url) || './');
  })());
});
