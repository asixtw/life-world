'use strict';

const RepeatRule = (() => {
  const day = value => new Date(value + 'T12:00:00Z');
  const weekday = value => (day(value).getUTCDay() + 6) % 7;

  function monthLength(value) {
    const end = day(value.slice(0, 7) + '-01');
    end.setUTCMonth(end.getUTCMonth() + 1, 0);
    return end.getUTCDate();
  }

  function matches(rule, value) {
    if (!rule) return false;
    if (rule.kind === 'week') return rule.weekdays.includes(weekday(value));
    const date = Number(value.slice(-2));
    if (rule.kind === 'date') return date === (rule.date === 'last' ? monthLength(value) : rule.date);
    if (rule.weekday !== weekday(value)) return false;
    // 同一週幾相隔七天；再往後一週跨月，即為最後一個。
    return rule.ordinal === 'last' ? date + 7 > monthLength(value) : Math.ceil(date / 7) === rule.ordinal;
  }

  function expand(rule, start, end, overrides = {}) {
    if (!start || !end || start > end) return [];
    const dates = [];
    const cursor = day(start);
    for (let count = 0; ; count++) {
      const value = cursor.toISOString().slice(0, 10);
      if (count >= 10000) throw new Error('這段安排超過可編輯日期數，請縮短期間。');
      if (overrides[value] ?? matches(rule, value)) dates.push(value);
      if (value === end) return dates;
      cursor.setUTCDate(cursor.getUTCDate() + 1);
    }
  }

  function restore(action, start, end) {
    const stored = action.dates;
    // 保存的日期清單優先。只有舊資料完全缺少日期時，才沿用舊星期設定。
    if (!Array.isArray(stored)) {
      const weekdays = [...new Set(action.weekdays ?? [])].sort();
      return { dates:weekdays.length ? expand({ kind:'week', weekdays }, start, end) : [], weekdays };
    }
    const dates = [...new Set(stored)].sort();
    const inRange = dates.filter(value => value >= start && value <= end);
    if (!inRange.length) return { dates, weekdays:[] };
    const weekdays = [...new Set(inRange.map(weekday))].sort();
    // 已存日期都屬於這組星期。算出期間內理應有幾天，即可檢查是否有漏排。
    const days = (day(end) - day(start)) / 86400000 + 1;
    const firstWeekday = weekday(start);
    const expectedCount = weekdays.reduce((count, value) => {
      const offset = (value - firstWeekday + 7) % 7;
      return count + Math.ceil((days - offset) / 7);
    }, 0);
    return { dates, weekdays:expectedCount === inRange.length ? weekdays : [] };
  }

  return { expand, restore, matches, monthLength };
})();
if (typeof module !== 'undefined') module.exports = RepeatRule;
