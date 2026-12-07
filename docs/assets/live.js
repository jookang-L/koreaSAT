/* ============================================================
   출결 아케이드 — 구글 시트 읽기 규칙 ('학생명단출석부', '일자별 수업시간표')
   tools/build_data.py 의 parse_program_rows, parse_schedule_rows 와 같은 규칙입니다.
   (한쪽을 고치면 다른 쪽도 같이 고쳐 주세요)

   '학생명단출석부' 형식
     암벽등반 출석부          ← A~E열 중 첫 칸: "프로그램이름 출석부"
     순번 | 학번 | 이름       ← 머리글 (학번·이름 칸 위치를 여기서 찾음)
     담당자 | 30921 | 이다온  ← 순번 자리에 '담당자'면 담당 학생
     1 | 30209 | 김예은
   "퍼스널컬러1,2,3 출석부"처럼 쓰면 퍼스널컬러1·2·3 모두에 같은 명단을 넣습니다.
   ============================================================ */
(function (root) {
  'use strict';

  /* CSV 한 덩어리를 2차원 배열로 (따옴표·쉼표·줄바꿈 포함 칸 처리) */
  function parseCSV(text) {
    const rows = [];
    let row = [];
    let cell = '';
    let quoted = false;
    const s = String(text).replace(/^﻿/, '');
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (quoted) {
        if (c === '"') {
          if (s[i + 1] === '"') { cell += '"'; i++; } else { quoted = false; }
        } else {
          cell += c;
        }
      } else if (c === '"') {
        quoted = true;
      } else if (c === ',') {
        row.push(cell); cell = '';
      } else if (c === '\n' || c === '\r') {
        if (c === '\r' && s[i + 1] === '\n') i++;
        row.push(cell); rows.push(row); row = []; cell = '';
      } else {
        cell += c;
      }
    }
    if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
    return rows;
  }

  /* 프로그램 이름 정리: 띄어쓰기 제거 + 표기 차이 보정 */
  function norm(name, aliases) {
    let n = String(name).replace(/\s+/g, '');
    for (const [a, b] of Object.entries(aliases || {})) n = n.split(a).join(b);
    return n;
  }

  /* "퍼스널컬러1,2,3" -> [퍼스널컬러1, 퍼스널컬러2, 퍼스널컬러3] */
  function expandTitle(title, aliases) {
    const t = norm(title, aliases).replace(/,+$/, '');
    const m = t.match(/^(.*?)(\d+(?:,\d+)+)$/);
    if (m) return m[2].split(',').filter(Boolean).map((n) => m[1] + n);
    return t ? [t] : [];
  }

  function toSid(v) {
    const n = Number(String(v).replace(/\s+/g, ''));
    if (!Number.isFinite(n)) return null;
    const sid = Math.trunc(n);
    return sid >= 10000 && sid <= 99999 ? sid : null;
  }

  /* rows: 2차원 배열 -> { 프로그램이름: { students:[학번], leaders:[학번], names:{학번:이름} } } */
  function parseRosterSheet(rows, aliases) {
    const programs = {};
    let cur = null;
    let cols = { no: 0, sid: 1, name: 2 };
    for (const raw of rows) {
      const cells = raw.map((c) => String(c == null ? '' : c).trim());
      const first = cells.slice(0, 5).find((c) => c !== '') || '';
      const compact = first.replace(/\s+/g, '');
      if (compact.endsWith('출석부')) {
        cur = expandTitle(compact.slice(0, -3), aliases);
        for (const n of cur) programs[n] = programs[n] || { students: [], leaders: [], names: {} };
        cols = { no: 0, sid: 1, name: 2 };
        continue;
      }
      if (!cur || !cur.length) continue;
      const hi = cells.indexOf('학번');
      if (hi !== -1) {
        const ni = cells.indexOf('이름');
        const oi = cells.indexOf('순번');
        cols = { sid: hi, name: ni !== -1 ? ni : hi + 1, no: oi !== -1 ? oi : 0 };
        continue;
      }
      const sid = toSid(cells[cols.sid]);
      if (sid == null) continue;
      const leader = (cells[cols.no] || '').replace(/\s+/g, '') === '담당자';
      for (const n of cur) {
        const p = programs[n];
        if (!p.students.includes(sid)) p.students.push(sid);
        if (leader && !p.leaders.includes(sid)) p.leaders.push(sid);
        p.names[sid] = cells[cols.name] || '';
      }
    }
    return programs;
  }

  /* '일자별 수업시간표' -> [{ date, label, dow(1=월…7=일), periods: { '1': [프로그램] } }]
     머리글('1교시'…) 줄 아래에서, A열에 'N월 N일'이 있는 줄만 읽습니다.
     한 칸에 프로그램이 여러 개면 줄바꿈으로 구분합니다.
     tools/build_data.py 의 parse_schedule_rows 와 같은 규칙입니다. */
  function parseScheduleSheet(rows, aliases, year) {
    const clean = (v) => String(v == null ? '' : v).replace(/_x000D_/g, '').replace(/\r/g, '').trim();
    const pcols = [];
    const schedule = [];
    for (const raw of rows) {
      const cells = raw.map(clean);
      if (!pcols.length) {
        cells.forEach((c, i) => {
          const m = c.match(/^(\d+)\s*교시/);
          if (m) pcols.push([i, Number(m[1])]);
        });
        continue;
      }
      const label = cells[0] || '';
      const m = label.match(/(\d+)\s*월\s*(\d+)\s*일/);
      if (!m) continue;
      const month = Number(m[1]);
      const day = Number(m[2]);
      const d = new Date(year, month - 1, day);
      if (d.getMonth() !== month - 1 || d.getDate() !== day) continue; // 없는 날짜
      const periods = {};
      for (const [i, p] of pcols) {
        const progs = (cells[i] || '').split('\n').filter((x) => x.trim()).map((x) => norm(x, aliases));
        if (progs.length) periods[p] = progs;
      }
      const two = (n) => String(n).padStart(2, '0');
      schedule.push({ date: `${year}-${two(month)}-${two(day)}`, label, dow: d.getDay() || 7, periods });
    }
    return schedule.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  }

  const api = { parseCSV, parseRosterSheet, parseScheduleSheet, expandTitle, norm };
  root.ArcadeLive = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
