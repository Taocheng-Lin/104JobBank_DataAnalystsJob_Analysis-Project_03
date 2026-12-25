'use strict';

// 只做一件事：依篩選條件從內嵌的職缺裡挑出符合的，重新計數、重畫圖表和清單。
// 薪資分級、年資分組這些定義都由 Python 給，這裡不另外定義一次。

const { jobs, bands, educations, undisclosed } = JSON.parse(
  document.getElementById('data').textContent,
);
const UNSTATED = '未註明';
const FIRST_ROWS = { skills: 20, list: 10 };

const filters = document.getElementById('filters');
const tip = document.getElementById('tip');
const chosen = new Set(); // 點選的技能
const expanded = { skills: false, list: false };

const $ = (selector) => document.querySelector(selector);
const rowsOf = (figure) => $(`[data-figure="${figure}"] tbody`);
const percent = (x) => `${Math.round(x * 100)}%`;
const wan = (x) => String(Number((x / 10000).toFixed(1)));

/** 數字和後面的中文字之間改成不斷行空白，和 Python 產生的文字一致。 */
const keepUnits = (text) => text.replace(/(\d) (?=[一-鿿])/g, '$1\u00a0');

/** 建立元素。文字一律當純文字放進去，職稱裡就算有標籤也不會被執行。 */
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children.map((child) => (typeof child === 'string' ? keepUnits(child) : child)));
  return node;
}

// ---------- 篩選 ----------

const rank = (education) => educations.indexOf(education);

/** 沒寫條件的職缺一律列出：沒寫不等於有要求。 */
function matcher() {
  const { family, city, years, education, q } = Object.fromEntries(new FormData(filters));
  const words = q.toLowerCase().split(/\s+/);
  return (job) => {
    const text = `${job.title} ${job.company}`.toLowerCase();
    return (
      (!family || job.family === family) &&
      (!city || job.cities.includes(city)) &&
      (!years || job.min_years === null || job.min_years <= Number(years)) &&
      (!education || job.min_education === null || rank(job.min_education) <= rank(education)) &&
      words.every((word) => text.includes(word)) &&
      [...chosen].every((skill) => job.skills.includes(skill))
    );
  };
}

/** 篩選條件寫在網址裡，可以加書籤或分享。 */
function address() {
  const query = new URLSearchParams();
  for (const [name, value] of new FormData(filters)) if (value.trim()) query.set(name, value.trim());
  if (chosen.size) query.set('skills', [...chosen].join(','));
  return query.size ? `#jobs?${query}` : '#jobs';
}

function restore() {
  const query = new URLSearchParams(location.hash.replace(/^#jobs\?/, ''));
  for (const field of filters.elements) {
    if (!field.name) continue;
    field.value = query.get(field.name) ?? '';
    if (field.selectedIndex === -1) field.value = ''; // 網址裡的選項不存在
  }
  const known = new Set(jobs.flatMap((job) => job.skills));
  chosen.clear();
  for (const skill of (query.get('skills') ?? '').split(',')) if (known.has(skill)) chosen.add(skill);
}

// ---------- 圖表 ----------

function tally(found, namesOf) {
  const rows = new Map();
  for (const job of found) {
    for (const name of namesOf(job)) {
      if (!rows.has(name)) rows.set(name, { name, jobs: 0, companies: new Set() });
      rows.get(name).jobs += 1;
      rows.get(name).companies.add(job.company);
    }
  }
  return rows;
}

function shareCell(count, total, name) {
  const share = count / total;
  return el(
    'td',
    { class: 'plot' },
    el(
      'div',
      {
        class: name === UNSTATED ? 'track quiet' : 'track',
        style: `--v: ${share.toFixed(4)}; --h: ${share.toFixed(4)}`,
        'data-value': percent(share),
        'data-note': `${name}：${total} 個職缺裡有 ${count} 個`,
      },
      el('span', { class: 'bar' }),
      el('span', { class: 'value' }, percent(share)),
    ),
  );
}

function drawSkills(found) {
  const rows = [...tally(found, (job) => job.skills).values()].sort(
    (a, b) => b.jobs - a.jobs || b.companies.size - a.companies.size || (a.name < b.name ? -1 : 1),
  );
  rowsOf('skills').replaceChildren(
    ...firstRows('skills', rows, '項技能').map((row) =>
      el(
        'tr',
        {},
        el(
          'th',
          { scope: 'row' },
          el(
            'button',
            { type: 'button', 'data-skill': row.name, 'aria-pressed': String(chosen.has(row.name)) },
            row.name,
          ),
        ),
        shareCell(row.jobs, found.length, row.name),
        el('td', { class: 'num extra' }, String(row.jobs)),
        el('td', { class: 'num' }, String(row.companies.size)),
      ),
    ),
  );
}

/** 組別固定不變，篩選時才看得出是哪一組變多變少。 */
function drawGroups(figure, names, namesOf) {
  return (found) => {
    const counts = tally(found, namesOf);
    rowsOf(figure).replaceChildren(
      ...names.map((name) => {
        const count = counts.get(name)?.jobs ?? 0;
        return el(
          'tr',
          {},
          el('th', { scope: 'row' }, name),
          shareCell(count, found.length, name),
          el('td', { class: 'num' }, String(count)),
        );
      }),
    );
  };
}

function bandOf(job) {
  if (job.min_years === null) return UNSTATED;
  return bands.find(([, low, high]) => low <= job.min_years && job.min_years <= high)[0];
}

const citiesByJobs = [...tally(jobs, (job) => job.cities).values()]
  .sort((a, b) => b.jobs - a.jobs)
  .map((row) => row.name);
const drawYears = drawGroups('job-years', [...bands.map(([name]) => name), UNSTATED], (job) => [
  bandOf(job),
]);
const drawEducation = drawGroups(
  'job-education',
  [...educations.filter((level) => jobs.some((job) => job.min_education === level)), UNSTATED],
  (job) => [job.min_education ?? UNSTATED],
);
const drawCities = drawGroups('job-cities', citiesByJobs, (job) => job.cities);

const showsPay = (job) => job.level !== null && job.level !== undisclosed;
const FLOOR = 40_000;
const STEP = 50_000;
const scaleEnd =
  Math.ceil(
    Math.max(STEP, ...jobs.filter(showsPay).map((job) => job.monthly_high ?? job.monthly_low)) / STEP,
  ) * STEP;

/** 5 萬那一格不標字：它緊鄰最重要的 4 萬線，兩個標籤會疊在一起。 */
function drawScale() {
  const label = (amount, name) =>
    el('span', { class: name, style: `--x: ${amount / scaleEnd}` }, `${wan(amount)} 萬`);
  $('.scale').append(label(FLOOR, 'limit'));
  for (let amount = 2 * STEP; amount <= scaleEnd; amount += STEP) $('.scale').append(label(amount, ''));
}

function monthlyText({ monthly_low: low, monthly_high: high }) {
  return high === null ? `${wan(low)} 萬以上` : `${wan(low)}–${wan(high)} 萬`;
}

function drawRanges(found) {
  const rows = found.filter(showsPay).sort((a, b) => b.monthly_low - a.monthly_low);
  $('.ranges').hidden = !rows.length;
  $('[data-figure="ranges"] .empty').hidden = rows.length > 0;
  rowsOf('ranges').replaceChildren(
    ...rows.map((job) => {
      const from = job.monthly_low / scaleEnd;
      const to = (job.monthly_high ?? job.monthly_low) / scaleEnd;
      return el(
        'tr',
        {},
        jobCell(job),
        el(
          'td',
          {},
          el(
            'div',
            {
              class: 'range',
              style: `--step: ${STEP / scaleEnd}; --limit: ${FLOOR / scaleEnd}`,
              'data-value': payText(job),
              'data-note': `${job.title}，${job.company}`,
            },
            el('span', {
              class: job.monthly_high === null ? 'span open' : 'span',
              style: `--from: ${from}; --to: ${to}`,
            }),
          ),
        ),
        el('td', { class: 'num' }, monthlyText(job)),
      );
    }),
  );
}

// ---------- 職缺清單 ----------

function jobCell(job) {
  const title = /^https:\/\//.test(job.url)
    ? el('a', { href: job.url, target: '_blank', rel: 'noopener noreferrer' }, job.title)
    : job.title;
  return el('th', { scope: 'row' }, title, el('span', { class: 'company' }, job.company));
}

const PERIODS = { month: '月薪', year: '年薪', hour: '時薪', day: '日薪', parttime: '部分工時月薪' };

function payText({ level, period, low, high }) {
  if (level === undisclosed) return '面議';
  if (low === null) return '未註明';
  const inWan = low >= 10_000;
  const amount = (x) => (inWan ? wan(x) : x.toLocaleString('en-US'));
  const unit = inWan ? ' 萬' : ' 元';
  const range = high === null ? `${amount(low)}${unit}以上` : `${amount(low)}–${amount(high)}${unit}`;
  return `${PERIODS[period] ?? ''} ${range}`.trim();
}

/** 手機上沒有欄位標題，「未註明」「不拘」前面要補上是哪一項條件。 */
function requirementCell(name, text) {
  const bare = text === UNSTATED || text === '不拘';
  return el('td', {}, ...(bare ? [el('span', { class: 'narrow-only' }, name)] : []), text);
}

function yearsText(years) {
  if (years === null) return UNSTATED;
  return years ? `${years} 年以上` : '不拘';
}

function educationText(education) {
  if (education === null) return UNSTATED;
  return ['不拘', '高中職以下'].includes(education) ? education : `${education}以上`;
}

function drawList(found) {
  const rows = [...found].sort((a, b) => (a.posted < b.posted ? 1 : a.posted > b.posted ? -1 : 0));
  rowsOf('list').replaceChildren(
    ...firstRows('list', rows, '個職缺').map((job) =>
      el(
        'tr',
        {},
        jobCell(job),
        el('td', {}, job.cities.join('、') || '地點未註明'),
        requirementCell('年資', yearsText(job.min_years)),
        requirementCell('學歷', educationText(job.min_education)),
        el('td', {}, payText(job)),
        el('td', {}, el('time', { datetime: job.posted }, shortDate(job.posted))),
        el('td', {}, ...job.skills.flatMap((skill, i) => [i ? '、' : '', el('span', {}, skill)])),
      ),
    ),
  );
}

function shortDate(day) {
  const [, month, date] = day.split('-').map(Number);
  return `${month}/${date}`;
}

/** 長清單先列前幾筆，其餘按「顯示全部」。 */
function firstRows(name, rows, unit) {
  const button = $(`[data-more="${name}"]`);
  button.hidden = rows.length <= FIRST_ROWS[name];
  button.textContent = keepUnits(
    expanded[name] ? `只看前 ${FIRST_ROWS[name]} ${unit}` : `顯示全部 ${rows.length} ${unit}`,
  );
  return expanded[name] ? rows : rows.slice(0, FIRST_ROWS[name]);
}

// ---------- 更新畫面 ----------

function drawCount(found) {
  const companies = new Set(found.map((job) => job.company)).size;
  const few = found.length && found.length < 10 ? '數量少，比例只能當參考。' : '';
  $('#count').replaceChildren(
    el('span', {}, `符合條件的有 ${found.length} 個職缺，來自 ${companies} 家公司。${few}`),
    ...[...chosen].map((skill) =>
      el(
        'button',
        { type: 'button', class: 'chip', 'data-skill': skill, 'aria-label': `取消技能 ${skill}` },
        skill,
      ),
    ),
  );
}

function render() {
  const found = jobs.filter(matcher());
  drawCount(found);
  $('#results').hidden = !found.length;
  $('#nothing').hidden = found.length > 0;
  if (!found.length) return;
  for (const draw of [drawSkills, drawYears, drawEducation, drawCities, drawRanges, drawList]) draw(found);
  document.querySelectorAll('.explore [data-marks]').forEach(prepareMarks);
}

function update() {
  hideTip();
  render();
  history.replaceState(null, '', address());
  // 捲到下面才改條件時，筆數會被固定的篩選列擋住：回到結果的開頭
  const covered = Math.max(0, filters.getBoundingClientRect().bottom);
  if ($('#count').getBoundingClientRect().top < covered - 1) {
    $('#count').scrollIntoView({ behavior: 'instant' });
  }
}

filters.addEventListener('input', update);
filters.addEventListener('submit', (event) => event.preventDefault());
filters.addEventListener('reset', () => {
  chosen.clear();
  setTimeout(update); // 這個事件發生時，欄位還沒清空
});
document.addEventListener('click', (event) => {
  const button = event.target.closest('button');
  const { skill, more } = button?.dataset ?? {};
  if (skill) {
    if (!chosen.delete(skill)) chosen.add(skill);
    update();
    $(`#skills [data-skill="${CSS.escape(skill)}"]`)?.focus(); // 重畫後把焦點還給同一個技能
  }
  if (more) {
    expanded[more] = !expanded[more];
    render();
    // 收合後頁面變短，不跟著按鈕走就會停在後面的段落
    if (!expanded[more]) button.scrollIntoView({ behavior: 'instant', block: 'center' });
  }
});
window.addEventListener('hashchange', () => {
  if (location.hash.startsWith('#jobs?')) openFromAddress();
});

function openFromAddress() {
  restore();
  render();
  $('#jobs').scrollIntoView();
}

// ---------- 提示框：滑鼠停留或鍵盤移到長條上都看得到 ----------

function showTip(mark, x, y) {
  tip.replaceChildren(el('strong', {}, mark.dataset.value), el('span', {}, mark.dataset.note));
  tip.hidden = false;
  const { width, height } = tip.getBoundingClientRect();
  const left = Math.max(8, Math.min(x - width / 2, innerWidth - width - 8));
  tip.style.left = `${left}px`;
  tip.style.top = `${y - height - 12 > 8 ? y - height - 12 : y + 20}px`;
}

function showTipAbove(mark) {
  const { left, width, top } = mark.getBoundingClientRect();
  showTip(mark, left + width / 2, top);
}

function hideTip() {
  tip.hidden = true;
}

/** 滑鼠移開或頁面捲動後：鍵盤選著的長條繼續顯示，其他的收起來。 */
function settleTip() {
  const mark = tip.hidden ? null : $('[data-value]:focus-visible');
  if (mark) showTipAbove(mark);
  else hideTip();
}

/** 每張圖只佔一個 Tab 停靠點，用方向鍵在長條之間移動。 */
function prepareMarks(body) {
  body.querySelectorAll('[data-value]').forEach((mark, i) => {
    mark.tabIndex = i ? -1 : 0;
    mark.setAttribute('role', 'img');
    mark.setAttribute('aria-label', `${mark.dataset.value}，${mark.dataset.note}`);
  });
}

function pointAt(event) {
  const mark = event.target.closest?.('[data-value]');
  if (mark) showTip(mark, event.clientX, event.clientY);
  else settleTip();
}

document.addEventListener('pointerup', pointAt);
document.addEventListener('pointermove', (event) => {
  if (event.pointerType !== 'touch') pointAt(event); // 手指滑過是在捲頁面，點一下才算
});
document.addEventListener('focusin', ({ target }) => {
  if (target.matches('[data-value]:focus-visible')) showTipAbove(target);
  else if (!target.matches('[data-value]')) hideTip();
});
window.addEventListener('scroll', settleTip, { passive: true });

const MOVES = { ArrowDown: [1, 0], ArrowUp: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1] };
const marksIn = (row) => [...(row?.querySelectorAll('[data-value]:not([hidden])') ?? [])];

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') hideTip();
  const mark = event.target;
  const body = mark.closest('[data-marks]');
  if (!body || !(event.key in MOVES) || !mark.matches('[data-value]')) return;
  const [down, across] = MOVES[event.key];
  const row = mark.closest('tr');
  const column = marksIn(row).indexOf(mark) + across;
  const marks = marksIn(body.rows[row.sectionRowIndex + down]);
  const next = marks[down ? Math.min(column, marks.length - 1) : column];
  if (!next) return;
  event.preventDefault();
  mark.tabIndex = -1;
  next.tabIndex = 0;
  next.focus();
});

// ---------- 開始 ----------

for (const city of citiesByJobs) filters.elements.city.append(el('option', {}, city));
drawScale();
document.querySelectorAll('[data-marks]').forEach(prepareMarks);
if (location.hash.startsWith('#jobs?')) openFromAddress();
else render();
