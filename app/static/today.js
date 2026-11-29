'use strict';

const TodayUI = (() => {
  function completed(goal, world) {
    const ids = new Set(world?.today_done_action_ids);
    return (goal?.actions || []).filter(action => ids.has(action.id)).length;
  }

  function repairCopy(date, count) {
    const [, month, day] = date.split('-').map(Number);
    const label = `${month}/${day}`;
    return {
      message: `${label} 沒有紀錄。3 天內補記，可以保住 ${count} 天連續。`,
      button: `補記 ${label}`,
    };
  }

  function portrait(mood) {
    const image = {
      calm: 'lumi-idle', happy: 'lumi-welcome', missing_you: 'lumi-quiet',
      celebrate: 'lumi-celebrate',
    }[mood] || 'lumi-idle';
    const path = `/static/art/design-v1/${image}`;
    return `<img class="today-portrait" src="${path}-512.png" srcset="${path}-256.png 1x, ${path}-512.png 2x" alt="" width="144" height="144">`;
  }

  function view(world, owner, name, loading = false) {
    const welcome = `<header class="world-welcome"><h1>${esc(name?.trim() || '你')}，歡迎回來。</h1><p>每一段投入，都值得被留下。</p></header>`;
    const {mood = 'calm', message} = world?.lumi || {};
    const character = BirthUI.homeView(owner, portrait(mood),
      mood === 'missing_you' ? '你可以暫時離開，但你的世界永遠歡迎你回來。' : message ? esc(message) : null, portrait('happy'));
    const lumiCard = `<section class="card home-lumi today-lumi today-lumi--${esc(mood)}"><img class="today-room" src="/static/art/room-v1/room-furnished-v1.webp" alt=""><img class="world-cabinet" src="/static/art/cabinet.png" alt=""><img class="world-plant" src="/static/art/plant.png" alt="">${character}</section>`;
    if (!world) return `<div class="today-page">${welcome}${lumiCard}${loading
      ? '<p role="status" class="muted">正在讀取今天的習慣…</p>'
      : '<section class="card"><p role="alert">暫時無法讀取最新資料，請重試。</p><button type="button" class="primary" data-home-retry>重新讀取</button></section>'}</div>`;

    const {streak} = world;
    const firstDay = streak.current === 0 && streak.last_record_date === null;
    const streakLabel = streak.current > 0 ? `🔥 連續 ${streak.current} 天` :
      firstDay ? '今天開始第 1 天' : '今天重新開始第 1 天';
    const goals = world.goals.filter(GoalsUI.open);
    const goal = goals.length === 1 ? goals[0] : null;
    const ids = new Set(world.today_done_action_ids);
    const habits = mapHomeHabitOverview(goal).items;
    const hatchPending = BirthUI.pending(owner);
    const rows = habits.map(action => `<li class="home-habit-row today-row">
      <strong>${esc(action.title)}</strong><span>${esc(action.progress ?? '—')}/${esc(action.target ?? '—')}</span>
      ${ids.has(action.actionId) ? '<span class="today-done">✓ 已完成</span>' :
        `<button type="button" class="secondary" data-quick-action="${esc(action.actionId)}" data-goal="${esc(goal.id)}"${hatchPending ? ' data-hatch-wait disabled' : ''}>做完了</button>`}
    </li>`).join('');
    const record = goal ? `record?goal=${encodeURIComponent(goal.id)}` : 'record';
    const repair = streak.repairable_dates.map(date => {
      const copy = repairCopy(date, streak.repairable_streaks?.[date] ?? streak.current);
      return `<section class="card today-repair"><p>${esc(copy.message)}</p>
        ${link(record + (goal ? '&' : '?') + 'repair=' + encodeURIComponent(date), copy.button, 'secondary')}</section>`;
    }).join('');
    const daysLeft = goal?.deadline
      ? Math.max(0, Math.round((Date.parse(goal.deadline) - Date.parse(goal.today)) / 86400000))
      : null;
    const goalCard = goal ? `<details class="card today-goal"><summary>${esc(goal.title)}${daysLeft !== null
      ? `<span>截止日 ${esc(goal.deadline)} · 剩 ${daysLeft} 天</span>` : ''}</summary>
      ${link('goal/' + goal.id, '查看目標', 'secondary')}
      ${goal.status === 'awaiting_review' ? link('goal/' + goal.id, '查看並回顧', 'text-button') : ''}
      ${goal.status === 'needs_setup' ? link('goal/' + goal.id, '補齊目標設定', 'text-button') : ''}
    </details>` : goals.length
      ? `<section class="card"><h2>請先整理目前挑戰</h2>${link('goals', '整理目標', 'secondary')}</section>`
      : `<section class="card">${link('goal-new', '建立新目標', 'secondary')}</section>`;
    return `<div class="today-page">
      ${welcome}
      <div class="today-status" aria-label="連續紀錄">
        <strong>${streakLabel}</strong>
        ${firstDay ? '' : `<details><summary aria-label="凍結 ❄ ${streak.freezes_left}">❄ ${streak.freezes_left}</summary>
          <p>漏一天會自動用掉 1 個，連續 7 天補回 1 個，最多 2 個。</p>
        </details>`}
        ${streak.today_done ? '<span class="today-done">今天已完成</span>' : ''}
      </div>
      ${lumiCard}
      <section class="card today-habits"><h2>今天 ${completed(goal, world)}/3</h2>
        ${rows && !world.experiences?.length && !ids.size && streak.last_record_date === null
          ? '<p class="today-first-tip">點一下完成今天的第一次紀錄</p>' : ''}
        ${rows ? `<ul role="list" aria-label="我的三個習慣">${rows}</ul>` :
          goal ? '<p>三個習慣資料尚未完整，請進入目標補設定。</p>' : ''}
      </section>
      ${link(record, '記錄其他進度', 'primary')}
      ${repair}${goalCard}
    </div>`;
  }

  function enableQuickConfirmation() {
    for (const button of document.querySelectorAll('[data-hatch-wait]')) {
      delete button.dataset.hatchWait;
      button.disabled = false;
    }
  }

  const attempts = new Map();
  function clearOwner(owner) {
    for (const key of attempts.keys()) if (key.startsWith(owner + ':')) attempts.delete(key);
  }
  function open(target) {
    const goal = state.world?.goals.find(item => item.id === target.dataset.goal);
    const action = goal?.actions.find(item => item.id === target.dataset.quickAction);
    if (!state.me || !action || !GoalsUI.open(goal)
        || state.world.today_done_action_ids?.includes(action.id)) return;
    const owner = state.me.owner_id;
    const row = target.closest?.('.today-row');
    const startTime = state.world.user?.server_now;
    const timeReadAt = state.worldReadAt;
    const key = owner + ':' + action.id;
    const sheet = document.querySelector('#quick-confirm');
    const previous = attempts.get(key);
    sheet.innerHTML = `<form novalidate>
      <h2 id="quick-confirm-title">${esc(action.title)}，做完了？</h2>
      <fieldset data-quick-fields>
        ${QuantityUI.fields({actions: [action]}, [{action_id: action.id, quantity: previous?.quantity || '1'}], esc, {compact: true})}
        <label class="field">備註<textarea name="note" maxlength="20000" placeholder="想記一句話嗎？（選填）">${esc(previous?.note || '')}</textarea></label>
      </fieldset>
      <p role="alert" data-quick-error></p>
      <div class="button-row"><button class="primary">確認</button><button type="button" class="secondary" data-quick-cancel>取消</button></div>
    </form>`;
    const form = sheet.querySelector('form');
    const fields = form.querySelector('[data-quick-fields]');
    const input = form.querySelector('[data-quantity-input]');
    const confirm = form.querySelector('.primary');
    const cancel = form.querySelector('[data-quick-cancel]');
    const error = form.querySelector('[data-quick-error]');
    let busy = false;
    input.required = true;
    fields.disabled = !!previous?.uncertain;
    input.oninput = () => {error.textContent = '';};
    cancel.onclick = () => sheet.close();
    sheet.oncancel = event => {if (busy) event.preventDefault();};
    form.onsubmit = async event => {
      event.preventDefault();
      event.stopPropagation();
      if (busy) return;
      const quantity = input.value;
      const note = form.elements.note.value;
      // 由提交驗證顯示一致的錯誤文案，仍保留完整數量的精度與上限。
      const invalid = input.validity.badInput ? '請輸入完整的活動數量。' :
        Number(quantity) <= 0 ? '請輸入大於 0 的數量。' : ExperienceValidation.quantity(quantity);
      if (invalid) {
        error.textContent = invalid;
        return;
      }

      let attempt = attempts.get(key);
      busy = true;
      fields.disabled = cancel.disabled = true;
      const release = busyControl(confirm, '正在確認…');
      const releaseRow = busyControl(target, '✓ 確認中…');
      row?.classList.add('today-row-pending');
      error.textContent = '';
      try {
        if (!attempt || (!attempt.uncertain && (attempt.quantity !== quantity || attempt.note !== note))) {
          // 使用短期快照的權威時間。時間較舊或快跨日才重新核對，避免沿用昨天的日期。
          const recentlyRead = startTime && performance.now() - timeReadAt < 15000;
          const awayFromMidnight = recentlyRead && !localInput(startTime).endsWith('23:59');
          const me = awayFromMidnight ? {owner_id: owner, server_now: startTime} : await api('/auth/me');
          if (me.owner_id !== owner || state.me?.owner_id !== owner) throw new Error('工作階段已變更，請重新開啟世界。');
          const raw = note.trim() ? note : `完成：${action.title}`;
          const body = {raw_text: raw, occurred_at: me.server_now, goal_id: goal.id,
            contributions: [{action_id: action.id, quantity}]};
          attempt = {quantity, note, body, createId: requestId('quick-create:' + key, body)};
          attempts.set(key, attempt);
        }
        // 回應不明時保存原內容和冪等鍵。取得草稿後只重送確認。
        attempt.uncertain = true;
        attempt.draft ??= await api('/experiences/drafts', {
          method: 'POST', body: {...attempt.body, request_id: attempt.createId},
        });
        const draft = attempt.draft;
        const body = {expected_revision: draft.revision, summary: attempt.body.raw_text,
          contributions: attempt.body.contributions};
        const receipt = await api('/drafts/' + draft.id + '/confirm', {
          method: 'POST', body: {...body, request_id: requestId('confirm:' + draft.id, body)},
        });
        attempts.delete(key);
        if (state.me?.owner_id === owner) {
          state.guestSaveNoticePending = true;
          window.ProductGuideUI?.confirmed();
          sheet.close();
          await celebrateConfirmation(receipt);
        }
      } catch (failure) {
        if (state.me?.owner_id !== owner) {
          attempts.delete(key);
          sheet.close();
          sheet.replaceChildren();
          return;
        }
        if (attempt && failure.status >= 400 && failure.status < 500) attempt.uncertain = false;
        error.textContent = failure.message;
      } finally {
        busy = false;
        release();
        releaseRow();
        row?.classList.remove('today-row-pending');
        cancel.disabled = false;
        fields.disabled = !!attempts.get(key)?.uncertain;
      }
    };
    sheet.showModal();
  }

  return {completed, repairCopy, portrait, view, open, clearOwner, enableQuickConfirmation};
})();

if (typeof module !== 'undefined') module.exports = TodayUI;
