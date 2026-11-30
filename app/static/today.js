'use strict';

const TodayUI = (() => {
  function dailyProgress(goal, world) {
    if (goal?.status !== 'active') return null;
    const habits = mapHomeHabitOverview(goal);
    if (habits.dataStatus !== 'ready' || habits.items.some(item => item.scheduleStatus === 'unavailable')) return null;

    let dateFormat;
    try {
      dateFormat = new Intl.DateTimeFormat('sv-SE', {
        timeZone: habits.timezone, year: 'numeric', month: '2-digit', day: '2-digit',
      });
    } catch (error) {
      if (error instanceof RangeError) return null;
      throw error;
    }

    // /state 的 today_done_action_ids 使用帳號時區。排程與已採計經歷都依目標時區的今日核對。
    const items = habits.items.filter(item => item.nextScheduledDate === habits.today);
    const scheduled = new Set(items.map(item => item.actionId));
    const done = new Set();
    for (const experience of world.experiences) {
      if (experience.goal_id !== goal.id || !experience.contributions?.length) continue;
      const occurred = new Date(experience.occurred_at);
      if (!Number.isFinite(occurred.getTime()) || dateFormat.format(occurred) !== habits.today) continue;
      for (const {action_id} of experience.contributions) {
        if (scheduled.has(action_id)) done.add(action_id);
      }
    }
    const total = items.length;
    return {items, done, total, allDone: total > 0 && done.size === total,
      label: total ? `今天 ${done.size}/${total}` : '今天沒有安排'};
  }

  function validWorld(world) {
    return Array.isArray(world?.goals) && world.goals.every(goal => goal?.id &&
      ['active', 'awaiting_review', 'needs_setup', 'completed', 'ended'].includes(goal.status)) &&
      Array.isArray(world.experiences) && Array.isArray(world.streak?.repairable_dates) &&
      Number.isFinite(world.streak.current) && Array.isArray(world.tasks) && Array.isArray(world.drafts);
  }

  function lifecycle(world, owner) {
    const goals = world.goals.filter(GoalsUI.open);
    if (goals.length > 1) return {kind: 'multiple'};
    const [goal] = goals;
    if (goal) {
      if (goal.status === 'needs_setup') return {kind: 'setup', goal};
      if (goal.status === 'awaiting_review') return {kind: 'awaiting', goal};
      const progress = dailyProgress(goal, world);
      return {kind: progress ? 'active' : 'setup', goal, progress};
    }
    // 只考慮最近一次完成，避免看完後逐筆回到較舊的成果。
    const latest = world.goals.filter(item => item.status === 'completed' && Number.isFinite(Date.parse(item.completed_at)))
      .sort((a, b) => Date.parse(b.completed_at) - Date.parse(a.completed_at))[0];
    return latest && !CelebrationUI.isCompletionReviewed(owner, latest)
      ? {kind: 'completed', goal: latest} : {kind: 'no-goal'};
  }

  function repairCopy(date, count) {
    const [, month, day] = date.split('-').map(Number);
    const label = `${month}/${day}`;
    return {
      message: `${label} 沒有紀錄。3 天內補記，可以保住 ${count} 天連續。`,
      button: `補記 ${label}`,
    };
  }

  function portrait(mood, size = 144) {
    const image = {
      calm: 'lumi-idle', happy: 'lumi-welcome', missing_you: 'lumi-quiet',
      celebrate: 'lumi-celebrate',
    }[mood] || 'lumi-idle';
    const path = `/static/art/design-v1/${image}`;
    return `<img class="today-portrait" src="${path}-512.png" srcset="${path}-256.png 256w, ${path}-512.png 512w" sizes="${size}px" alt="" width="${size}" height="${size}">`;
  }

  function streakView(streak, record, hasGoal) {
    const firstDay = streak.current === 0 && streak.last_record_date === null;
    const label = streak.current > 0 ? `🔥 連續 ${streak.current} 天` :
      firstDay ? '今天開始第 1 天' : '今天重新開始第 1 天';
    const repair = streak.repairable_dates.map(date => {
      const copy = repairCopy(date, streak.repairable_streaks?.[date] ?? streak.current);
      const route = record + (hasGoal ? '&' : '?') + 'repair=' + encodeURIComponent(date);
      return `<section class="today-repair"><p>${esc(copy.message)}</p>
        ${link(route, copy.button, 'secondary')}</section>`;
    }).join('');
    return `<details class="today-status">
      <summary><strong>${label}</strong><span>連續紀錄詳情</span></summary>
      <div class="today-streak-detail">
        <p>凍結剩餘 ${esc(streak.freezes_left)} 個。漏一天會自動用掉 1 個，連續 7 天補回 1 個，最多 2 個。</p>
        ${streak.today_done ? '<p class="today-done">今天已記錄</p>' : ''}
        ${repair}
      </div>
    </details>`;
  }

  function goalContent({kind, goal, progress}, world, record) {
    const goalRoute = goal && 'goal/' + encodeURIComponent(goal.id);
    if (kind === 'multiple') return `<section class="card today-state"><h2>請先整理目前挑戰</h2>
      ${link('goals', '整理目標', 'primary')}</section>`;
    if (kind === 'setup') return `<section class="card today-state"><h2>${esc(goal.title)}</h2>
      <p>${goal.status === 'needs_setup' ? '請先補齊目標設定。' : '今天的安排暫無法確認。'}</p>
      ${link(goalRoute, '查看設定', 'primary')}</section>`;
    if (kind === 'awaiting') return `<section class="card today-state"><h2>${esc(goal.title)}</h2>
      <p>這段挑戰可以回顧了。</p>${link(goalRoute + '?section=gd-records', '查看並回顧', 'primary')}</section>`;
    if (kind === 'completed') return `<section class="card today-state"><h2>${esc(goal.title)}</h2>
      <p>這段成果已收藏。</p>${link(goalRoute + '?review=1', '回顧這段成果', 'primary')}</section>`;
    if (kind === 'no-goal') return `${link('goal-new', '開始一個新目標', 'primary')}
      <div class="today-life-links">
        ${link('record', '<strong>記錄生活</strong><span>留下一段真實經過</span>', 'card today-life-link')}
        ${link('private-notes', '<strong>私人筆記</strong><span>寫給自己的想法</span>', 'card today-life-link')}
      </div>`;

    const rows = progress.items.map(action => `<li class="home-habit-row today-row">
      <strong>${esc(action.title)}</strong><span>${esc(action.progress)}/${esc(action.target)}</span>
      ${progress.done.has(action.actionId) ? '<span class="today-done">✓ 已完成</span>' :
        `<button type="button" class="secondary" data-quick-action="${esc(action.actionId)}" data-goal="${esc(goal.id)}">做完了</button>`}
    </li>`).join('');
    const firstTip = rows && !world.experiences.length && world.streak.last_record_date === null;
    return `<section class="card today-habits"><h2>${progress.label}</h2>
      ${firstTip ? '<p class="today-first-tip">點一下完成今天的第一次紀錄</p>' : ''}
      ${progress.allDone ? '<p class="today-first-tip">今天安排的活動都已記錄。</p>' : ''}
      ${rows ? `<ul role="list" aria-label="今日安排">${rows}</ul>` : ''}
      </section>
      ${progress.allDone ? link(goalRoute, '查看目前挑戰', 'primary') : link(record, '記錄其他進度', 'primary')}
      <details class="card today-goal"><summary>${esc(goal.title)}<span>截止日 ${esc(goal.deadline)}</span></summary>
        ${link(goalRoute, '查看目標', 'secondary')}
      </details>`;
  }

  function view(world, name, loading = false, owner) {
    const home = validWorld(world) && !loading ? lifecycle(world, owner) : null;
    const compact = home?.kind === 'no-goal';
    const welcome = `<header class="world-welcome"><h1>${esc(name?.trim() || '你')}，歡迎回來。</h1>${compact ? '' :
      '<p>每一段投入，都值得被留下。</p>'}</header>`;
    const {mood = 'calm', message} = home ? world.lumi || {} : {};
    const lumiMessage = mood === 'missing_you' ? '你可以暫時離開，但你的世界永遠歡迎你回來。' :
      compact ? '照自己的步調，慢慢前進。' : message || '照自己的步調，慢慢前進。';
    const character = `<div class="hero-copy"><h2>Lumi</h2><p>${esc(lumiMessage)}</p></div>${portrait(mood)}`;
    const lumiCard = `<section class="card home-lumi today-lumi today-lumi--${esc(mood)}"><img class="today-room" src="/static/art/room-v1/room-furnished-v1.webp" alt=""><img class="world-cabinet" src="/static/art/cabinet.png" alt=""><img class="world-plant" src="/static/art/plant.png" alt="">${character}</section>`;
    if (!home) return `<div class="today-page">${welcome}${lumiCard}${loading
      ? '<p role="status" class="muted">正在讀取你的世界…</p>'
      : '<section class="card"><p role="alert">暫時無法讀取最新資料，請重試。</p><button type="button" class="primary" data-home-retry>重新讀取</button></section>'}</div>`;

    const record = home.goal && GoalsUI.open(home.goal) && home.goal.status !== 'needs_setup'
      ? `record?goal=${encodeURIComponent(home.goal.id)}` : 'record';
    return `<div class="today-page${compact ? ' today-page--no-goal' : ''}">
      ${welcome}
      ${streakView(world.streak, record, record !== 'record')}
      ${lumiCard}
      ${goalContent(home, world, record)}
    </div>`;
  }

  const attempts = new Map();
  function clearOwner(owner) {
    for (const key of attempts.keys()) if (key.startsWith(owner + ':')) attempts.delete(key);
  }
  function open(target) {
    const goal = state.world?.goals.find(item => item.id === target.dataset.goal);
    const action = goal?.actions.find(item => item.id === target.dataset.quickAction);
    const progress = dailyProgress(goal, state.world);
    if (!state.me || !action || !progress?.items.some(item => item.actionId === action.id)
        || progress.done.has(action.id)) return;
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
          const awayFromMidnight = recentlyRead && !localInput(startTime, goal.schedule_timezone).endsWith('23:59');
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

  return {dailyProgress, lifecycle, validWorld, repairCopy, portrait, view, open, clearOwner};
})();

if (typeof module !== 'undefined') module.exports = TodayUI;
