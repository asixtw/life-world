'use strict';

const CelebrationUI = (() => {
  const seen = new Set();
  const completionState = new Map();

  function claimDisplay(id, storage) {
    if (!id || seen.has(id)) return false;
    const key = 'lifeworld:celebrated:' + id;
    try {
      if (storage?.getItem(key)) return false;
      storage?.setItem(key, '1');
    } catch {
      // 儲存空間不可用時，同一頁仍只播一次。
    }
    seen.add(id);
    return true;
  }

  function storedCompletion(key) {
    try {
      return window.localStorage.getItem(key) ?? completionState.get(key);
    } catch {
      return completionState.get(key);
    }
  }

  function storeCompletion(key, value) {
    completionState.set(key, value);
    try {window.localStorage.setItem(key, value);} catch {}
  }

  // 讀取 API 只有 goal id 與完成時間。用這兩個欄位找回此裝置曾收到的 completion_id。
  function receiptKey(owner, goalId, confirmedAt) {
    return `lifeworld:completion:${owner}:${goalId}:${Date.parse(confirmedAt)}`;
  }

  function rememberCompletion(owner, receipt) {
    if (receipt.completion_id) {
      storeCompletion(receiptKey(owner, receipt.goal_id, receipt.confirmed_at), receipt.completion_id);
    }
  }

  function completionId(owner, goal) {
    return storedCompletion(receiptKey(owner, goal.id, goal.completed_at));
  }

  function reviewedKey(owner, goal) {
    const id = completionId(owner, goal);
    return id ? `lifeworld:completion-reviewed:${owner}:${id}` :
      receiptKey(owner, goal.id, goal.completed_at) + ':reviewed';
  }

  function isCompletionReviewed(owner, goal) {
    return !!(storedCompletion(reviewedKey(owner, goal)) ||
      storedCompletion(receiptKey(owner, goal.id, goal.completed_at) + ':reviewed'));
  }

  function finishCompletionReview(owner, goal) {
    storeCompletion(reviewedKey(owner, goal), '1');
  }

  function claimCompletionAnimation(owner, goal) {
    const id = completionId(owner, goal);
    if (!id) return false;
    const key = `lifeworld:completion-animated:${owner}:${id}`;
    if (storedCompletion(key)) return false;
    storeCompletion(key, '1');
    return true;
  }

  function copy(world, receipt, activeGoal) {
    const experience = world.experiences.find(item => item.id === receipt.experience_id);
    const goal = world.goals.find(item => item.id === experience?.goal_id);
    const first = world.streak.current === 1 && world.experiences.length === 1 && !!experience;
    const quantities = new Map((experience?.contributions || []).map(item => [item.action_id, item.quantity]));
    // 到期目標的正式經歷可能還有待採計的數量，首頁完成數仍以已採計為準。
    for (const item of goal?.pending_contributions || []) {
      if (item.experience_id === experience.id && !quantities.has(item.action_id)) {
        quantities.set(item.action_id, item.quantity);
      }
    }
    const quantityLines = (goal?.actions || []).flatMap(action =>
      quantities.has(action.id) ? [`${action.title} +${QuantityUI.format(quantities.get(action.id))}`] : []);
    const today = TodayUI.dailyProgress(activeGoal, world)?.label;
    return {
      title: first ? '第一天！' : `連續 ${world.streak.current} 天`,
      detail: [...quantityLines, today].filter(Boolean).join(' · '),
    };
  }

  return {claimDisplay, copy, rememberCompletion, isCompletionReviewed, finishCompletionReview, claimCompletionAnimation};
})();

async function celebrateConfirmation(receipt) {
  const owner = state.me?.owner_id;
  const before = state.world?.streak?.current;
  const overlay = document.querySelector('#celebration');
  let finished = false;
  const finish = () => {
    finished = true;
    overlay.close();
    navigate('world', {reuseWorld:true});
  };
  async function readCelebration() {
    try {
      const world = await readWorld();
      if (finished) return;
      if (owner !== state.me?.owner_id) {
        overlay.close();
        return;
      }
      const goals = world.goals.filter(GoalsUI.open);
      const activeGoal = goals.length === 1 ? goals[0] : null;
      const copy = CelebrationUI.copy(world, receipt, activeGoal);
      let storage;
      try {storage = window.sessionStorage;} catch {}
      if (!CelebrationUI.claimDisplay(receipt.reward_event_id || receipt.experience_id, storage)) {
        finish();
        return;
      }
      overlay.innerHTML = `
        ${TodayUI.portrait('celebrate')}
        <h2 id="celebration-title" class="${world.streak.current === before + 1 ? 'celebration-increment' : ''}">${esc(copy.title)}</h2>
        ${copy.detail ? `<p>${esc(copy.detail)}</p>` : ''}
        <button type="button" class="primary">繼續</button>`;
      overlay.querySelector('button').onclick = finish;
    } catch (error) {
      if (finished) return;
      if (owner !== state.me?.owner_id) {
        overlay.close();
        return;
      }
      // 正式經歷已保存，重試僅讀取 /state。
      overlay.innerHTML = `<h2 id="celebration-title">已確認保存</h2>
        <p role="alert">${esc(error.message)}</p>
        <button type="button" class="primary">重新讀取</button>
        <button type="button" class="secondary">繼續</button>`;
      const [retry, proceed] = overlay.querySelectorAll('button');
      retry.onclick = async () => {
        retry.disabled = proceed.disabled = true;
        await readCelebration();
      };
      proceed.onclick = finish;
    }
    if (!overlay.open) overlay.showModal();
    overlay.querySelector('button')?.focus();
  }
  overlay.innerHTML = '<h2 id="celebration-title">已確認保存</h2><p role="status">正在讀取最新進度…</p>';
  overlay.showModal();
  // 讓已提交的結果立即可見，待資料讀回再顯示正式連續天數。
  overlay.oncancel = event => {event.preventDefault(); if (overlay.querySelector('button')) finish();};
  await readCelebration();
}

if (typeof module !== 'undefined') module.exports = CelebrationUI;
