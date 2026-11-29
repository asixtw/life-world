'use strict';

window.OnboardingMetrics = (() => {
  const key = 'lw:onboarding-metrics';
  let pending = Promise.resolve();

  function read() {
    return JSON.parse(sessionStorage.getItem(key));
  }

  function send(event, session, csrf) {
    const body = {event, session_id:session.id};
    if (event === 'first_confirmed') body.elapsed_ms = session.elapsed;
    const headers = {'Content-Type':'application/json'};
    if (csrf) headers['X-CSRF-Token'] = csrf;
    // 背景送出並依事件順序保存。任一步失敗都由目前流程直接略過。
    pending = pending.then(async () => {
      const response = await fetch('/api/onboarding/events', {
        method:'POST', headers, body:JSON.stringify(body), keepalive:true,
        credentials:csrf?'same-origin':'omit', signal:AbortSignal.timeout(5000),
      });
      if (!response.ok) throw new Error('上手事件未保存');
    }).catch(() => {});
  }

  function landing() {
    try {
      const previous = read();
      if (previous && !previous.owner) return;
      const session = {id:crypto.randomUUID(), landedAt:Date.now()};
      sessionStorage.setItem(key, JSON.stringify(session));
      send('landing', session);
    } catch {}
  }

  function start(owner, csrf) {
    try {
      const session = read();
      if (!session || session.owner) return;
      session.owner = owner;
      sessionStorage.setItem(key, JSON.stringify(session));
      send('start', session, csrf);
    } catch {}
  }

  function firstConfirmed(owner, csrf) {
    try {
      const session = read();
      if (!session || session.owner !== owner || session.elapsed !== undefined) return;
      session.elapsed = Math.max(0, Date.now()-session.landedAt);
      sessionStorage.setItem(key, JSON.stringify(session));
      send('first_confirmed', session, csrf);
    } catch {}
  }
  return {landing, start, firstConfirmed};
})();
