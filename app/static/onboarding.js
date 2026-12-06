'use strict';

const OnboardingUI = (() => {
  const routes = ['start/goal', 'start/deadline', 'start/habits'];
  let draft;
  let submitting = false;

  function current() {
    // 首次設定的輸入只在同一個 owner 的工作階段內沿用。
    if (draft?.owner !== state.me.owner_id) {
      draft = {owner:state.me.owner_id, title:'', example:null, deadline:'', custom:false, actions:null};
    }
    return draft;
  }
  function routeFor(route) {
    const d = current();
    if (!d.title.trim() || !routes.includes(route)) return routes[0];
    return route === routes[2] && !d.actions ? routes[1] : route;
  }
  function pickDeadline(deadline) {
    const d = current(), start = GoalsUI.today();
    if (deadline < start) throw new Error('截止日不可早於今天。');
    if (deadline !== d.deadline || d.start !== start || !d.actions) {
      const schedule = OnboardingModel.habitSchedule(d.example, GoalsUI.allDays(start,deadline));
      if (!schedule.dates.length) {
        throw new Error('請選擇至少包含一個週一、週三或週五的期限。');
      }
      const titles = d.actions?.map(action => action.title) ?? OnboardingModel.habitTitles(d.example);
      d.actions = titles.map(title => ({
        title, unit:'次', per_occurrence:'1', cycle:schedule.cycle, weekdays:[...schedule.weekdays], dates:[...schedule.dates],
        repeatEditor:GoalsUI.weeklyEditor([...schedule.weekdays]),
      }));
      d.deadline = deadline;
      d.start = start;
    }
    navigate(routes[2]);
  }
  function view(route) {
    const d = current(), step = routes.indexOf(route)+1;
    const showRepeatEditor = step === 3 && GoalsUI.repeatEditorEnabled();
    let fields;
    if (step === 1) {
      fields = `<div class="start-options">${OnboardingModel.examples.map((title,i) =>
        `<button type="button" class="secondary" data-start-example="${i}" aria-pressed="${d.example===title}">${title}</button>`
      ).join('')}</div><div class="field space-top"><input id="start-title" aria-label="目標名稱" maxlength="160" value="${esc(d.title)}" placeholder="或自己寫，例如：讀完 12 本書"></div><button class="primary" ${d.title.trim()?'':'disabled'}>下一步</button>`;
    } else if (step === 2) {
      fields = `<div class="start-options">${[30,60,90].map(days =>
        `<button type="button" class="secondary" data-start-days="${days}">${days} 天${days===90?'（建議）':''}</button>`
      ).join('')}<button type="button" class="secondary" data-start-custom aria-expanded="${d.custom}" aria-controls="start-custom-fields">自己選日期</button></div>
      <div id="start-custom-fields" ${d.custom?'':'hidden'}><div class="field space-top"><label for="start-date">截止日</label><input id="start-date" type="date" min="${GoalsUI.today()}" max="9999-12-31" value="${esc(d.deadline)}" ${d.custom?'required':'disabled'}></div><button class="primary">下一步</button></div>`;
    } else {
      fields = `<p>先從小的開始，之後隨時可以改。</p>${d.actions.map((a,i) => {
        const nameField = `<div class="field"><label for="start-habit-${i}">習慣 ${i+1}</label><input id="start-habit-${i}" data-start-habit="${i}" maxlength="160" value="${esc(a.title)}"></div>`;
        const panel = `<div data-start-calendar="${i}"></div>`;
        return showRepeatEditor
          ? `<details class="start-repeat-habit" name="start-repeat-habits"><summary><span class="start-repeat-name">${esc(a.title.trim() || '習慣 ' + (i+1))}</span><span class="start-repeat-rhythm">${esc(GoalsUI.repeatRhythm(a))}</span></summary>${nameField}${panel}</details>`
          : `<div class="start-habit">${nameField}<details><summary>調整天數</summary>${panel}</details></div>`;
      }).join('')}${showRepeatEditor
        ? `<div class="start-repeat-actions"><button class="primary">就這樣開始</button>${link(routes[1],'上一步','text-button')}</div>`
        : '<button class="primary space-top">就這樣開始</button>'}`;
    }
    const habitsTitle = d.example === '每週運動 3 次' ? '週一、三、五做這三件事' : '每天做這三件事';
    return `<section class="narrow start-flow"><div class="start-progress"><progress max="3" value="${step}" aria-label="首次設定進度"></progress><span>${step}/3</span></div>
      <h1 tabindex="-1">${['你想完成什麼？','預計什麼時候完成？',habitsTitle][step-1]}</h1>
      <form id="start-form" class="card${showRepeatEditor?' start-repeat-form':''}" data-step="${step}">${fields}</form>
      ${step>1&&!showRepeatEditor?link(routes[step-2],'上一步','text-button'):''}</section>`;
  }
  function setTitle(input, example) {
    const d = current();
    if (d.title !== input || d.example !== example) d.actions = null;
    d.title = input;
    d.example = example;
    $('#start-title').value = input;
    $('#start-form button.primary').disabled = !input.trim();
    document.querySelectorAll('[data-start-example]').forEach(button => {
      button.setAttribute('aria-pressed', String(OnboardingModel.examples[Number(button.dataset.startExample)]===example));
    });
  }
  function showCalendar(panel) {
    const d = current(), index = Number(panel.dataset.startCalendar);
    panel.innerHTML = GoalsUI.calendar(d.actions[index],index,d.start,d.deadline,'start');
  }

  document.addEventListener('toggle', event => {
    const habit = event.target;
    const panel = habit.querySelector?.(':scope > [data-start-calendar]');
    if (!panel) return;
    if (habit.open && !panel.firstChild) showCalendar(panel);
    if (!habit.matches('.start-repeat-habit')) return;
    if (!habit.open) {
      // 收合只移除月曆 DOM，規則與日期留在同一份習慣草稿。
      panel.replaceChildren();
      return;
    }
    // 等同組舊列收合與月曆掛載後定位，讓上方快捷列避開底部行動列。
    requestAnimationFrame(() => {
      if (!habit.isConnected || !habit.open) return;
      habit.querySelector('summary').scrollIntoView({block:'start'});
      panel.querySelector('.gj-shortcuts')?.scrollIntoView({block:'nearest'});
    });
  }, true);
  document.addEventListener('input', event => {
    const input = event.target;
    if (input.id === 'start-title') setTitle(input.value,null);
    if (input.matches('[data-start-habit]')) {
      const index = Number(input.dataset.startHabit);
      current().actions[index].title = input.value;
      const habit = input.closest('.start-repeat-habit');
      if (habit) {
        habit.querySelector('.start-repeat-name').textContent = input.value.trim() || '習慣 ' + (index+1);
        GoalsUI.updateCalendarTitle(habit, input.value);
      }
    }
  });
  document.addEventListener('click', event => {
    const target = event.target.closest('#start-form button');
    if (!target || target.disabled || submitting) return;
    try {
      if (target.matches('[data-start-example]')) {
        const example = OnboardingModel.examples[Number(target.dataset.startExample)];
        setTitle(example,example);
      }
      if (target.matches('[data-start-days]')) {
        current().custom = false;
        pickDeadline(GoalsUI.add(GoalsUI.today(),Number(target.dataset.startDays)));
      }
      if (target.matches('[data-start-custom]')) {
        current().custom = true;
        target.setAttribute('aria-expanded','true');
        $('#start-custom-fields').hidden = false;
        $('#start-date').disabled = false;
        $('#start-date').required = true;
        $('#start-date').focus();
      }
      if (target.dataset.mode === 'start') {
        const d = current(), panel = target.closest('[data-start-calendar]');
        const habit = d.actions[Number(target.dataset.index)];
        GoalsUI.changeCalendar(target,habit,d.start,d.deadline);
        showCalendar(panel);
        const rhythm = panel.closest('.start-repeat-habit')?.querySelector('.start-repeat-rhythm');
        if (rhythm) rhythm.textContent = GoalsUI.repeatRhythm(habit);
        GoalsUI.calendarFocus(panel, target, {reveal:Boolean(rhythm)});
      }
    } catch (error) {showError(error);}
  });

  async function submit(form) {
    if (form.id !== 'start-form') return false;
    const d = current(), step = Number(form.dataset.step);
    if (step === 1) {
      if (d.title.trim()) navigate(routes[1]);
    } else if (step === 2) {
      if (d.custom && $('#start-date').value) pickDeadline($('#start-date').value);
    } else if (!submitting) {
      const inputs = [...form.querySelectorAll('[data-start-habit]')];
      const blank = inputs.find(input => !input.value.trim());
      if (blank) {
        const habit = blank.closest('.start-repeat-habit');
        if (habit) habit.open = true;
        blank.focus();
        throw new Error('每個習慣都要有名稱');
      }
      const emptySchedule = d.actions.findIndex(action => !action.dates.length);
      if (emptySchedule !== -1) {
        const panel = form.querySelector(`[data-start-calendar="${emptySchedule}"]`);
        const disclosure = panel.closest('details');
        if (disclosure) {
          disclosure.open = true;
          if (disclosure.matches('.start-repeat-habit')) {
            if (!panel.firstChild) showCalendar(panel);
            // 提交監聽解除停用後，聚焦共用編輯器讓使用者補上安排。
            setTimeout(() => panel.querySelector('[data-gj="cycle-week"]')?.focus(), 0);
          } else {
            disclosure.querySelector('summary').focus();
          }
        }
        throw new Error(`請為習慣 ${emptySchedule + 1} 至少安排一天。`);
      }
      const title = d.title.trim();
      const actions = d.actions.map(({unit,per_occurrence,dates,weekdays,cycle},i) =>
        ({title:inputs[i].value.trim(),unit,per_occurrence,dates,weekdays,cycle}));
      const body = {title,outcome:title,deadline:d.deadline,actions};
      const request_id = requestId('start-goal:'+d.owner,body);
      submitting = true;
      for (const input of inputs) input.readOnly = true;
      try {
        // 先記住本機呈現狀態，成功回應遺失時仍能在下次登入核對後接續孵化。
        BirthUI.prepare(d.owner);
        await api('/goals',{method:'POST',body:{...body,request_id}});
        if (state.me?.owner_id === d.owner) {
          // 目標建立成功即可開始儀式，進入世界時再讀取今日狀態。
          state.me.lumi_hatched = true;
          navigate('birth');
        }
      } finally {
        submitting = false;
        for (const input of inputs) input.readOnly = false;
      }
    }
    return true;
  }
  return {routeFor,view,submit};
})();
