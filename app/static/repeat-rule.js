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
    if (rule.kind === 'date') {
      return rule.dates.includes(date) || (rule.dates.includes('last') && date === monthLength(value));
    }
    if (rule.kind !== 'ordinal' || !rule.weekdays.includes(weekday(value))) return false;
    // 順位與星期各自複選。再往後一週跨月，即為該星期的最後一個。
    return rule.ordinals.includes(Math.ceil(date / 7)) ||
      (rule.ordinals.includes('last') && date + 7 > monthLength(value));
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
    const storedWeekdays = [...new Set(action.weekdays ?? [])].sort();
    // 只有舊資料缺少日期清單時，才用星期直接產生日期。
    if (!Array.isArray(stored)) {
      return {
        dates:storedWeekdays.length ? expand({kind:'week', weekdays:storedWeekdays}, start, end) : [],
        weekdays:storedWeekdays,
      };
    }
    const dates = [...new Set(stored)].sort();
    const inRange = dates.filter(value => value >= start && value <= end);
    if (action.cycle === 'week' && storedWeekdays.length) {
      // 規則欄位決定基本安排，明確保存的日期（含空清單）決定例外。
      const planned = new Set(expand({kind:'week', weekdays:storedWeekdays}, start, end));
      const selected = new Set(inRange);
      const overrides = {};
      for (const value of planned) {
        if (!selected.has(value)) overrides[value] = false;
      }
      for (const value of selected) {
        if (!planned.has(value)) overrides[value] = true;
      }
      return {dates, weekdays:storedWeekdays, overrides};
    }
    if (action.cycle === 'month' || !inRange.length) return { dates, weekdays:[] };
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
