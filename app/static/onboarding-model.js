'use strict';

const OnboardingModel = (() => {
  const examples = new Map([
    ['多益 800', ['背 20 個單字', '聽力 1 回', '做 10 題閱讀']],
    ['日檢 N2', ['背 20 個單字', '文法 1 課', '聽力 10 分鐘']],
    ['半馬完賽', ['跑步或快走 20 分鐘', '伸展 10 分鐘', '11 點前睡覺']],
    ['減重 5 公斤', ['記錄今天吃了什麼', '走路 8000 步', '不喝含糖飲料']],
    ['完成作品集', ['做 30 分鐘作品', '看 1 個參考案例', '寫下明天要做的一步']],
    ['每週運動 3 次', ['運動 20 分鐘', '伸展 10 分鐘', '準備明天的運動衣']],
  ]);
  function habitTitles(title, example) {
    return [...(examples.get(example) ?? [`花 10 分鐘做 ${title}`, '記下今天的進度', '為明天準備一件事'])];
  }
  function habitSchedule(example, days) {
    if (example !== '每週運動 3 次') return {cycle:'month', weekdays:[0,1,2,3,4,5,6], dates:[...days]};
    const weekdays = [0,2,4];
    // 日期以 UTC 的純日曆日轉換，星期一為 0，和 API 一致。
    return {cycle:'week', weekdays, dates:days.filter(day =>
      weekdays.includes((new Date(day + 'T12:00:00Z').getUTCDay() + 6) % 7))};
  }
  return {examples: [...examples.keys()], habitTitles, habitSchedule};
})();

if (typeof module === 'object') module.exports = OnboardingModel;
