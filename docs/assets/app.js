/* ============================================================
   출결 아케이드 — 3학년 수업 × 수능 이후 프로그램
   데이터(assets/data.enc.js)는 tools/build_data.py 로 만들고,
   비밀번호로 암호화되어 있어 브라우저에서만 풀립니다.
   ============================================================ */
(() => {
  'use strict';

  /* ---------- 저장소 (실패해도 동작하도록) ---------- */
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* 무시 */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* 무시 */ } },
  };
  const KEYS = { pw: 'arcade.pw', teacher: 'arcade.teacher', mode: 'arcade.mode', only: 'arcade.only' };

  const app = document.getElementById('app');
  const DOW = ['일', '월', '화', '수', '목', '금', '토'];
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pad2 = (n) => String(n).padStart(2, '0');
  const range = (n) => Array.from({ length: n }, (_, i) => i + 1);

  function hash(s) {
    let h = 2166136261;
    for (const ch of String(s)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }

  /* ---------- 픽셀 스프라이트 ---------- */
  function sprite(rows, pal, scale = 4, cls = '') {
    const h = rows.length;
    const w = Math.max(...rows.map((r) => r.length));
    let rects = '';
    rows.forEach((row, y) => {
      let x = 0;
      while (x < row.length) {
        const c = row[x];
        if (!pal[c]) { x++; continue; }
        let e = x + 1;
        while (e < row.length && row[e] === c) e++;
        rects += `<rect x="${x}" y="${y}" width="${e - x}" height="1" fill="${pal[c]}"/>`;
        x = e;
      }
    });
    return `<svg class="sprite ${cls}" viewBox="0 0 ${w} ${h}" width="${w * scale}" height="${h * scale}" shape-rendering="crispEdges" aria-hidden="true" focusable="false">${rects}</svg>`;
  }

  const MASCOT_PAL = { K: '#1b1f3b', D: '#1d4aa3', B: '#2f6fdb', b: '#7fb2ff', W: '#ffffff', w: '#d8dcf0', Y: '#ffcf33', P: '#ff8fab' };
  const MASCOT = [
    '..KKKKKKKKKKK...',
    '.KDBBBBBBBBBBK..',
    '.KDbbbbbbbbbBWK.',
    '.KDbBBBBBBBBBWK.',
    '.KDBBKBBBBKBBWK.',
    '.KDBBKBBBBKBBWK.',
    '.KDBBBBBBBBBBwK.',
    '.KDBPBBBBBBPBWK.',
    '.KDBBBKBBKBBBwK.',
    '.KDBBBBKKBBBBWK.',
    '.KDBYYYYYYYBBwK.',
    '.KDBYKYKKYYBBWK.',
    '.KDBYYYYYYYBBWK.',
    '.KDBBBBBBBBBBwK.',
    '..KKKKKKKKKKKKK.',
    '...KK......KK...',
    '..KKK......KKK..',
  ];

  const CLOUD = [
    '.....WWWW.......',
    '...WWWWWWWW.WW..',
    '.WWWWWWWWWWWWWW.',
    'WWWWWWWWWWWWWWWW',
    'LLWWWWWWWWWWWWLL',
    '.LLLLLLLLLLLLLL.',
  ];

  const IP = { K: '#1b1f3b', W: '#ffffff', Y: '#ffcf33', O: '#c99400', R: '#ff4f5e', G: '#4ccf4e', B: '#5bb8ff', S: '#c9cde6' };
  const ICONS = {
    coin: ['..KKKK..', '.KYYYYK.', 'KYWYYYOK', 'KYWYYYOK', 'KYYYYYOK', 'KYYYYOOK', '.KOOOOK.', '..KKKK..'],
    star: ['....Y....', '...YYY...', 'YYYYYYYYY', '.YYYYYYY.', '..YYYYY..', '.YYYOYYY.', '.YYO.OYY.', 'YO.....OY'],
    cal: ['.K.....K.', 'KKKKKKKKK', 'KRRRRRRRK', 'KKKKKKKKK', 'KWWWWWWWK', 'KWKWKWKWK', 'KWWWWWWWK', 'KWKWKWWWK', 'KKKKKKKKK'],
    map: ['KKKKKKKKK', 'KGGBBGGGK', 'KGBBGGRGK', 'KBBGGRGGK', 'KBGGGGRGK', 'KGGGGGGRK', 'KGGRRGGGK', 'KGGGGGGGK', 'KKKKKKKKK'],
    lock: ['..KKKK..', '.K....K.', '.K....K.', 'KKKKKKKK', 'KYYYYYYK', 'KYYKKYYK', 'KYYKKYYK', 'KYYYYYYK', 'KKKKKKKK'],
    swap: ['...K.....', '..KK.....', '.KKKKKKK.', '..KK.....', '...K..K..', '......KK.', '.KKKKKKK.', '......KK.', '......K..'],
    search: ['.KKKK....', 'KWWWWK...', 'KWBBWK...', 'KWBWWK...', 'KWWWWK...', '.KKKKKK..', '.....KKK.', '......KKK', '.......K.'],
    people: ['.KKK.KKK.', 'KYYYKWWWK', 'KYKYKWKWK', 'KYYYKWWWK', '.KKK.KKK.', 'KRRRKBBBK', 'KRRRKBBBK', 'KKKKKKKKK'],
  };
  const icon = (name, scale = 3) => sprite(ICONS[name], IP, scale, 'icon');

  /* 선생님 아바타: 이름으로 머리·피부·옷 색과 모양이 정해지는 오리지널 픽셀 캐릭터 */
  const HAIR = ['#2b2140', '#5a3825', '#8b5a2b', '#1f2b4d', '#6b2f5f', '#c96f2c', '#3d3d3d', '#7a4d9e'];
  const SKIN = ['#ffdcbf', '#f7c99e', '#eab48a'];
  const SHIRT = ['#2f6fdb', '#ff6f61', '#36c24a', '#ff9f1c', '#8f5cf7', '#13b5b1', '#e84a8a', '#f2c12e'];
  const AV_STYLES = [
    ['..HHHHHH..', '.HHHHHHHH.', 'HHHHHHHHHH', 'HSSSSSSSSH', 'SSKSSSSKSS', 'SSKSSSSKSS', 'SPSSSSSSPS', '.SSSKKSSS.', '..SSSSSS..', '.CCCCCCCC.'],
    ['..HHHHHH..', '.HHHHHHHH.', 'HHHHHHHHHH', 'HHSSSSSSHH', 'HSKSSSSKSH', 'HSKSSSSKSH', 'HPSSSSSSPH', 'HSSSKKSSSH', 'HHSSSSSSHH', 'HCCCCCCCCH'],
    ['..HHHHHH..', '.HHHHHHHH.', 'HHHSSSSHHH', 'HSSSSSSSSH', 'SGGGSSGGGS', 'SGKGGGGKGS', 'SSSSSSSSSS', 'SPSSSSSSPS', '.SSSKKSSS.', '.CCCCCCCC.'],
    ['..HHHHHH..', '.HHHHHHHH.', 'HCCCCCCCCH', 'HSSSSSSSSH', 'SSKSSSSKSS', 'SSKSSSSKSS', 'SPSSSSSSPS', '.SSKKKKSS.', '..SSSSSS..', '.CCCCCCCC.'],
  ];
  function avatar(key, scale = 4) {
    const h = hash(key);
    const pal = {
      H: HAIR[h % HAIR.length],
      S: SKIN[(h >>> 3) % SKIN.length],
      C: SHIRT[(h >>> 6) % SHIRT.length],
      K: '#1b1f3b', G: '#1b1f3b', P: '#ff9aa8',
    };
    return sprite(AV_STYLES[(h >>> 9) % AV_STYLES.length], pal, scale, 'avatar');
  }

  /* 프로그램 태그 색 (같은 이름 계열은 같은 색) */
  const TAG_COLORS = [
    ['#ffe0ec', '#b3124b'], ['#dff0ff', '#0b5aa6'], ['#e2f9d6', '#22762f'], ['#fff1c4', '#8a5800'],
    ['#efe4ff', '#5b2aa8'], ['#ffe4d1', '#a84400'], ['#d6f7f2', '#0b6e62'], ['#f6e6d6', '#6e3f17'],
  ];
  function tagStyle(name) {
    const c = TAG_COLORS[hash(name.replace(/\d+$/, '')) % TAG_COLORS.length];
    return `--tb:${c[0]};--tf:${c[1]}`;
  }

  /* ---------- 하늘 ---------- */
  function paintSky() {
    const sky = document.getElementById('sky');
    if (!sky) return;
    const pal = { W: '#ffffff', L: '#d8f1ff' };
    sky.innerHTML = [['c1', 6], ['c2', 4], ['c3', 7], ['c4', 3]]
      .map(([c, s]) => `<div class="cloud ${c}">${sprite(CLOUD, pal, s)}</div>`).join('');
  }

  /* ---------- 암호 해제 ---------- */
  const b64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  async function decrypt(pw) {
    const enc = window.ARCADE_DATA;
    const te = new TextEncoder();
    const base = await crypto.subtle.importKey('raw', te.encode(pw), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt: b64(enc.salt), iterations: enc.iter, hash: 'SHA-256' },
      base, { name: 'AES-GCM', length: 256 }, false, ['decrypt'],
    );
    const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64(enc.iv) }, key, b64(enc.ct));
    return JSON.parse(new TextDecoder().decode(plain));
  }

  /* ---------- 상태 ---------- */
  const S = {
    data: null,
    teacher: null,
    mode: store.get(KEYS.mode) === 'map' ? 'map' : 'day',
    date: null,
    only: store.get(KEYS.only) === '1',
    scrollTo: null,
  };
  let D = null; // 데이터에서 미리 계산한 값

  function prepare(data) {
    const progSets = {};
    const leaders = {};
    for (const [name, p] of Object.entries(data.programs || {})) {
      progSets[name] = new Set(p.students);
      leaders[name] = new Set(p.leaders || []);
    }
    const dates = (data.schedule || []).filter((s) => s.dow >= 1 && s.dow <= 5);
    const maxP = {};
    for (const t of data.teachers) for (const s of t.slots) maxP[s.d] = Math.max(maxP[s.d] || 0, s.p);
    for (const d of dates) for (const p of Object.keys(d.periods)) maxP[d.dow] = Math.max(maxP[d.dow] || 0, Number(p));

    const teachers = data.teachers.map((t) => {
      const bySlot = {};
      for (const s of t.slots) (bySlot[`${s.d}-${s.p}`] = bySlot[`${s.d}-${s.p}`] || []).push(s);
      const subjects = [...new Set(t.slots.map((s) => (data.rosters[s.r] || {}).subject).filter(Boolean))];
      return { ...t, label: t.tag ? `${t.name}(${t.tag})` : t.name, bySlot, subjects };
    });
    teachers.sort((a, b) =>
      (b.slots.length > 0) - (a.slots.length > 0) ||
      a.name.localeCompare(b.name, 'ko') ||
      a.tag.localeCompare(b.tag, 'ko'));

    D = { progSets, leaders, dates, maxP, teachers, byKey: Object.fromEntries(teachers.map((t) => [t.key, t])) };
  }

  /* ---------- 날짜 도우미 ---------- */
  function todayISO() {
    const n = new Date();
    return `${n.getFullYear()}-${pad2(n.getMonth() + 1)}-${pad2(n.getDate())}`;
  }
  const isToday = (d) => d.date === todayISO();
  const md = (d) => { const [, m, dd] = d.date.split('-'); return `${+m}/${+dd}`; };
  const fmtDate = (d) => { const [, m, dd] = d.date.split('-'); return `${+m}월 ${+dd}일 (${DOW[d.dow]})`; };
  function defaultDate() {
    const t = todayISO();
    const ds = D.dates;
    const hit = ds.find((d) => d.date === t) || ds.find((d) => d.date > t) || ds[ds.length - 1];
    return hit ? hit.date : null;
  }
  const periodsOf = (dow) => D.maxP[dow] || 7;

  /* ---------- 계산 ---------- */
  function analyze(slot, day) {
    const roster = S.data.rosters[slot.r] || null;
    const progs = (day && day.periods[String(slot.p)]) || [];
    const known = progs.filter((p) => D.progSets[p]);
    const pend = progs.filter((p) => !D.progSets[p]);
    const hot = new Map();
    if (roster) {
      for (const sid of roster.students) {
        for (const p of known) {
          if (D.progSets[p].has(sid)) {
            if (!hot.has(sid)) hot.set(sid, []);
            hot.get(sid).push(p);
          }
        }
      }
    }
    return { roster, progs, known, pend, hot };
  }

  function dayStats(t, day) {
    let classes = 0;
    let pend = false;
    const uniq = new Set();
    for (const s of t.slots) {
      if (s.d !== day.dow) continue;
      classes++;
      const a = analyze(s, day);
      a.hot.forEach((_, sid) => uniq.add(sid));
      if (a.pend.length) pend = true;
    }
    return { classes, uniq: uniq.size, pend };
  }

  function programSummary(day) {
    const map = new Map();
    for (const [p, list] of Object.entries(day.periods)) {
      for (const name of list) {
        if (!map.has(name)) map.set(name, []);
        map.get(name).push(Number(p));
      }
    }
    return [...map.entries()].map(([name, ps]) => ({ name, ps: ps.sort((a, b) => a - b) }));
  }
  function periodText(ps) {
    if (ps.length === 1) return `${ps[0]}교시`;
    const contiguous = ps.every((p, i) => i === 0 || p === ps[i - 1] + 1);
    return contiguous ? `${ps[0]}~${ps[ps.length - 1]}교시` : `${ps.join('·')}교시`;
  }

  /* 교실 표기: '목요일은과학실B금요일은진로활동실4층' 처럼 요일별로 다르면 그날 교실만 */
  function roomFor(roster, slot) {
    const room = (roster && roster.room) || slot.room || '';
    const parts = [...room.matchAll(/([월화수목금])요일은(.+?)(?=[월화수목금]요일은|$)/g)];
    if (parts.length) {
      const hit = parts.find((m) => m[1] === DOW[slot.d]);
      if (hit) return hit[2];
    }
    return /^\d+$/.test(room) ? `${room}호` : room;
  }
  function shortLabel(slot) {
    const [block, abbr] = slot.label.includes('_') ? slot.label.split('_') : ['', slot.label];
    return block ? `${abbr} ${block}` : abbr;
  }

  /* ---------- 공통 조각 ---------- */
  function progTag(name, leader = false) {
    const pend = !D.progSets[name];
    return `<span class="tag${pend ? ' pend' : ''}"${pend ? '' : ` style="${tagStyle(name)}"`}>${esc(name)}${leader ? ' · 담당' : ''}${pend ? ' ?' : ''}</span>`;
  }

  function topbar() {
    return `<header class="topbar">
      <div class="mini-logo">${sprite(MASCOT, MASCOT_PAL, 2)}<span>출결 아케이드</span></div>
      <button class="px btn gray sm" type="button" data-action="lock">${icon('lock', 2)}잠그기</button>
    </header>`;
  }

  function footer() {
    if (!S.data || !S.data.generatedAt) return '';
    return `<footer class="foot">데이터 기준 ${esc(S.data.generatedAt)}</footer>`;
  }

  const loading = document.createElement('div');
  loading.className = 'loading';
  loading.innerHTML = '<span>LOADING...</span>';
  document.body.appendChild(loading);
  const showLoading = (on) => loading.classList.toggle('on', on);

  /* ---------- 화면: 잠금 ---------- */
  function renderLock(err = '', disabled = false) {
    document.title = '출결 아케이드';
    app.innerHTML = `
    <section class="screen lock">
      <div class="win px lock-win">
        <div class="win-title">${icon('coin')}<span>INSERT COIN</span></div>
        <div class="win-body center">
          <div class="mascot">${sprite(MASCOT, MASCOT_PAL, 6)}</div>
          <p class="kicker">수능 끝! 이제는</p>
          <h1 class="logo">출결 아케이드</h1>
          <p class="sub">3학년 수업 × 수능 이후 프로그램</p>
          <form class="lock-form" data-form="unlock">
            <label class="sr-only" for="pw">입장 비밀번호</label>
            <input id="pw" class="px px-input" type="password" placeholder="비밀번호 입력" autocomplete="current-password" required ${disabled ? 'disabled' : ''}>
            <button class="px btn" type="submit" ${disabled ? 'disabled' : ''}>START ▶</button>
          </form>
          <p class="err" role="alert">${esc(err)}</p>
          <p class="blink" aria-hidden="true">PRESS START</p>
        </div>
      </div>
    </section>`;
    const pw = document.getElementById('pw');
    if (pw && !disabled) pw.focus();
  }

  async function tryUnlock(pw, silent) {
    showLoading(true);
    try {
      const data = await decrypt(pw);
      S.data = data;
      prepare(data);
      store.set(KEYS.pw, pw);
      const saved = store.get(KEYS.teacher);
      S.teacher = saved && D.byKey[saved] ? D.byKey[saved] : null;
      S.date = defaultDate();
      render();
    } catch (e) {
      store.del(KEYS.pw);
      renderLock(silent ? '' : '비밀번호가 틀렸어요! 다시 도전!');
      if (!silent) {
        const w = app.querySelector('.lock-win');
        if (w) { w.classList.remove('shake'); void w.offsetWidth; w.classList.add('shake'); }
      }
    } finally {
      showLoading(false);
    }
  }

  /* ---------- 화면: 선생님 선택 ---------- */
  function renderSelect() {
    document.title = '선생님 선택 · 출결 아케이드';
    app.innerHTML = `
    <section class="screen">
      ${topbar()}
      <div class="win px">
        <div class="win-title">${icon('people')}<span>캐릭터 선택</span></div>
        <div class="win-body">
          <label class="search-label" for="q">선생님 이름을 검색하세요</label>
          <div class="search">${icon('search', 4)}<input id="q" class="px px-input" type="search" placeholder="예: 모영욱" autocomplete="off" spellcheck="false"></div>
          <p class="hint" id="hint" aria-live="polite"></p>
          <div class="chars" id="chars"></div>
        </div>
      </div>
      ${footer()}
    </section>`;
    const q = document.getElementById('q');
    q.addEventListener('input', () => fillChars(q.value));
    fillChars('');
    q.focus();
  }

  function fillChars(query) {
    const norm = (s) => String(s).replace(/\s+/g, '').toLowerCase();
    const qn = norm(query).replace(/(선생님|선생|쌤|샘)$/, '');
    let list = D.teachers;
    if (qn) list = list.filter((t) => norm(t.name + t.key + t.tag).includes(qn) || norm(t.subjects.join('')).includes(qn));
    else list = list.filter((t) => t.slots.length);
    document.getElementById('hint').textContent = qn
      ? `검색 결과 ${list.length}명`
      : `3학년 수업이 있는 선생님 ${list.length}명 · Lv은 이번 학기 3학년 주당 수업 시간이에요`;
    document.getElementById('chars').innerHTML = list.length
      ? list.map(charCard).join('')
      : `<p class="empty-msg">'${esc(query)}' 선생님을 찾지 못했어요. 이름을 다시 확인해 주세요.</p>`;
  }

  function charCard(t) {
    const n = t.slots.length;
    return `<button class="px char${n ? '' : ' dim'}" type="button" data-action="pick" data-key="${esc(t.key)}">
      <span class="char-av">${avatar(t.key, 4)}</span>
      <span class="char-name">${esc(t.name)}${t.tag ? `<small>${esc(t.tag)}</small>` : ''}</span>
      <span class="char-lv">Lv.${n}</span>
      <span class="char-sub">${n ? esc(t.subjects.join(' · ')) : '3학년 수업 없음'}</span>
    </button>`;
  }

  /* ---------- 화면: 선생님 메인 ---------- */
  function renderMain() {
    const t = S.teacher;
    document.title = `${t.label} 선생님 · 출결 아케이드`;
    const day = D.dates.find((d) => d.date === S.date) || D.dates[0];
    app.innerHTML = `
    <section class="screen">
      ${topbar()}
      <header class="win px hud">
        <div class="win-body">
          <span class="px hud-av">${avatar(t.key, 6)}</span>
          <div class="hud-info">
            <p class="hud-kicker">PLAYER</p>
            <h1 class="hud-name">${esc(t.name)} 선생님${t.tag ? `<small>${esc(t.tag)}</small>` : ''}</h1>
            <p class="hud-meta">${t.slots.length ? `3학년 수업 주 ${t.slots.length}시간 · ${esc(t.subjects.join(' · '))}` : '이번 학기 3학년 수업이 없어요'}</p>
          </div>
          <div class="hud-actions">
            <button class="px btn blue sm" type="button" data-action="change" aria-label="선생님 변경">${icon('swap', 2)}<span><span class="hide-sm">선생님 </span>변경</span></button>
          </div>
        </div>
      </header>
      <nav class="tabs" aria-label="보기 방식">
        <button class="px btn${S.mode === 'day' ? '' : ' gray'}" type="button" aria-pressed="${S.mode === 'day'}" data-action="mode" data-mode="day">${icon('cal', 2)}날짜별 보기</button>
        <button class="px btn${S.mode === 'map' ? '' : ' gray'}" type="button" aria-pressed="${S.mode === 'map'}" data-action="mode" data-mode="map">${icon('map', 2)}전체 기간 보기</button>
      </nav>
      ${!day ? '<p class="quiet">프로그램 일정이 없어요.</p>' : S.mode === 'day' ? dayView(t, day) : mapView(t)}
      ${footer()}
    </section>`;

    const strip = document.getElementById('stages');
    const cur = strip && strip.querySelector('[aria-current="true"]');
    if (cur) strip.scrollLeft = cur.offsetLeft - strip.clientWidth / 2 + cur.offsetWidth / 2;
    if (S.scrollTo) {
      const target = document.getElementById(`p-${S.scrollTo}`);
      S.scrollTo = null;
      if (target) requestAnimationFrame(() => target.scrollIntoView({ block: 'start', behavior: 'smooth' }));
    }
  }

  function stageBtn(t, d, i) {
    const st = dayStats(t, d);
    const cur = d.date === S.date;
    const hasProg = Object.keys(d.periods).length > 0;
    const label = `${fmtDate(d)}${st.uniq ? `, 프로그램 참여 학생 ${st.uniq}명` : ''}${st.pend ? ', 명단 미확정 프로그램 있음' : ''}`;
    return `<button class="px stage${hasProg ? '' : ' empty'}" type="button" data-action="date" data-date="${d.date}"${cur ? ' aria-current="true"' : ''} aria-label="${esc(label)}">
      ${isToday(d) ? '<span class="s-today">TODAY</span>' : ''}
      <span class="s-no">STAGE ${i + 1}</span>
      <span class="s-date">${md(d)}</span>
      <span class="s-dow">${DOW[d.dow]}요일</span>
      ${st.uniq ? `<span class="s-badge">${st.uniq}</span>` : ''}
      ${st.pend ? `<span class="s-q${st.uniq ? '' : ' solo'}">?</span>` : ''}
    </button>`;
  }

  function dayView(t, day) {
    const idx = D.dates.indexOf(day);
    const st = dayStats(t, day);
    const progs = programSummary(day);
    const rows = range(periodsOf(day.dow)).map((p) => periodRow(t, day, p)).join('');
    return `
      <div class="stages" id="stages">${D.dates.map((d, i) => stageBtn(t, d, i)).join('')}</div>
      <section class="win px day-sum">
        <div class="win-title">${icon('star', 2)}<span>STAGE ${idx + 1} · ${fmtDate(day)}</span>${isToday(day) ? '<span class="title-flag">TODAY</span>' : ''}</div>
        <div class="win-body">
          <div class="stats">
            <div class="px stat"><b>${st.classes}</b><span>3학년 수업</span></div>
            <div class="px stat hot"><b>${st.uniq}</b><span><span class="hide-sm">프로그램 </span>참여 학생</span></div>
            <div class="px stat"><b>${progs.length}</b><span>운영 프로그램</span></div>
          </div>
          ${progs.length
            ? `<div class="today-progs">${progs.map((p) => `<span class="tp">${progTag(p.name)}${periodText(p.ps)}</span>`).join('')}</div>`
            : '<p class="quiet">이날은 수능 이후 프로그램이 없어요. 모든 학생이 정규 수업에 참여해요.</p>'}
          <label class="toggle"><input type="checkbox" data-action="only"${S.only ? ' checked' : ''}><span class="px tg-box"></span>프로그램 참여 학생만 보기</label>
        </div>
      </section>
      <ol class="periods">${rows}</ol>`;
  }

  function periodRow(t, day, p) {
    const slots = t.bySlot[`${day.dow}-${p}`] || [];
    const progs = day.periods[String(p)] || [];
    const body = slots.length
      ? slots.map((s) => classCard(s, day)).join('')
      : `<div class="idle"><span class="idle-label">3학년 수업 없음</span>${progs.length ? `<span class="idle-progs">이 시간 프로그램 ${progs.map((n) => progTag(n)).join('')}</span>` : ''}</div>`;
    return `<li class="period${slots.length ? '' : ' off'}" id="p-${p}">
      <div class="px pnum"><b>${p}</b><small>교시</small></div>
      <div class="pbody">${body}</div>
    </li>`;
  }

  function classCard(s, day) {
    const a = analyze(s, day);
    const r = a.roster;
    if (!r) {
      return `<article class="win px card"><div class="win-title"><span>${esc(shortLabel(s))}</span><span class="room">${esc(s.room)}</span></div>
        <div class="win-body"><p class="quiet">이 수업의 수강생 명렬을 찾지 못했어요.</p></div></article>`;
    }
    const total = r.students.length;
    const out = a.hot.size;
    const inn = total - out;
    const others = r.teachers.filter((n) => n !== S.teacher.label);
    const tiles = r.students.map((sid) => stuTile(sid, a.hot.get(sid))).join('');
    const sum = out
      ? `<b>${total}명</b> 중 <b class="n-hot">${out}명</b> 프로그램 참여 → 교실 출석 예상 <b class="n-in">${inn}명</b>`
      : `<b>${total}명</b> 전원 교실 출석 예상${a.progs.length ? '' : ' · 이 시간엔 프로그램이 없어요'}`;
    return `<article class="win px card${out ? ' has-hot' : ''}">
      <div class="win-title"><span class="card-subj">${esc(r.subject)}<em>${esc(r.block)}</em></span><span class="room">${esc(roomFor(r, s))}</span></div>
      <div class="win-body">
        ${others.length ? `<p class="with">함께하는 선생님: ${esc(others.join(', '))}</p>` : ''}
        <div class="summary">
          <p class="sum-text">${sum}</p>
          <div class="px hp" role="img" aria-label="교실 ${inn}명, 프로그램 ${out}명"><span class="hp-in" style="flex:${inn} 0 0"></span><span class="hp-out" style="flex:${out} 0 0"></span></div>
          <div class="hp-legend"><span class="lg-in">■ 교실 ${inn}</span><span class="lg-out">■ 프로그램 ${out}</span></div>
        </div>
        ${a.pend.length ? pendingBox(a.pend) : ''}
        <div class="roster${S.only ? ' only' : ''}">${tiles}</div>
        <p class="only-empty quiet">이 시간 프로그램 참여 학생이 없어요. 전원 교실 출석!</p>
      </div>
    </article>`;
  }

  function stuTile(sid, progs) {
    const name = S.data.students[sid] || '?';
    const ban = Math.floor(sid / 100) % 100;
    const no = sid % 100;
    const hot = progs && progs.length;
    return `<div class="px stu${hot ? ' hot' : ''}">
      ${hot ? '<span class="px mark" aria-hidden="true">!</span>' : ''}
      <span class="stu-no">${ban}반 ${no}번</span>
      <span class="stu-name">${esc(name)}</span>
      ${hot ? `<span class="tags">${progs.map((p) => progTag(p, D.leaders[p] && D.leaders[p].has(sid))).join('')}</span>` : ''}
    </div>`;
  }

  function pendingBox(list) {
    return `<div class="px pending">
      <span class="px qb" aria-hidden="true">?</span>
      <div><b>${esc(S.data.pendingNote || '명단 미확정')}</b><span>이 시간 운영: ${list.map(esc).join(', ')} · 참여 학생은 아직 확인할 수 없어요</span></div>
    </div>`;
  }

  /* ---------- 전체 기간 맵 ---------- */
  function mapView(t) {
    if (!t.slots.length) {
      return `<section class="win px"><div class="win-title">${icon('map', 2)}<span>전체 기간 맵</span></div>
        <div class="win-body"><p class="quiet">이번 학기 3학년 수업이 없어서 표시할 내용이 없어요.</p></div></section>`;
    }
    const maxAll = Math.max(...D.dates.map((d) => periodsOf(d.dow)));
    const head = `<thead><tr><th scope="col">날짜</th>${range(maxAll).map((p) => `<th scope="col">${p}교시</th>`).join('')}<th scope="col">참여 학생</th></tr></thead>`;
    const body = D.dates.map((d) => {
      const st = dayStats(t, d);
      return `<tr class="${isToday(d) ? 'today' : ''}">
        <th scope="row"><button class="date-link" type="button" data-action="date" data-date="${d.date}">${md(d)} <small>${DOW[d.dow]}</small></button></th>
        ${range(maxAll).map((p) => `<td>${mapCell(t, d, p)}</td>`).join('')}
        <td class="total">${st.uniq || '-'}</td>
      </tr>`;
    }).join('');
    return `<section class="win px">
      <div class="win-title">${icon('map', 2)}<span>전체 기간 맵</span></div>
      <div class="win-body">
        <p class="map-help">칸을 누르면 그날 그 교시 명렬로 이동해요.</p>
        <div class="legend">
          <span><i class="lg lg-hot">3</i>프로그램 참여 학생 수</span>
          <span><i class="lg lg-zero">0</i>참여 학생 없음</span>
          <span><i class="lg lg-q">?</i>명단 미확정 프로그램 운영</span>
          <span><i class="lg lg-none"></i>3학년 수업 없음</span>
        </div>
        <div class="map-wrap"><table class="map">${head}<tbody>${body}</tbody></table></div>
      </div>
    </section>`;
  }

  function mapCell(t, d, p) {
    if (p > periodsOf(d.dow)) return '<span class="mnone"></span>';
    const slots = t.bySlot[`${d.dow}-${p}`] || [];
    if (!slots.length) return '<span class="mempty"></span>';
    const s = slots[0];
    const a = analyze(s, d);
    const n = a.hot.size;
    const label = `${md(d)} ${p}교시 ${shortLabel(s)}, 프로그램 참여 ${n}명${a.pend.length ? ', 명단 미확정 프로그램 있음' : ''}`;
    return `<button class="px mcell${n ? ' hot' : ''}" type="button" data-action="jump" data-date="${d.date}" data-p="${p}" aria-label="${esc(label)}">
      <span class="mc-subj">${esc(shortLabel(s))}</span>
      <span class="mc-room">${esc(roomFor(a.roster, s))}</span>
      <span class="mc-badge${n ? '' : ' zero'}">${n}</span>
      ${a.pend.length ? '<span class="mc-q">?</span>' : ''}
    </button>`;
  }

  /* ---------- 라우팅 ---------- */
  function render() {
    if (!S.data) return renderLock();
    if (!S.teacher) return renderSelect();
    return renderMain();
  }

  app.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]');
    if (!el || el.tagName === 'INPUT') return;
    const act = el.dataset.action;
    if (act === 'pick') {
      S.teacher = D.byKey[el.dataset.key] || null;
      if (S.teacher) store.set(KEYS.teacher, S.teacher.key);
      if (!S.date) S.date = defaultDate();
      window.scrollTo(0, 0);
      render();
    } else if (act === 'change') {
      S.teacher = null;
      store.del(KEYS.teacher);
      window.scrollTo(0, 0);
      render();
    } else if (act === 'lock') {
      store.del(KEYS.pw);
      S.data = null;
      S.teacher = null;
      D = null;
      window.scrollTo(0, 0);
      render();
    } else if (act === 'mode') {
      S.mode = el.dataset.mode === 'map' ? 'map' : 'day';
      store.set(KEYS.mode, S.mode);
      render();
    } else if (act === 'date') {
      S.date = el.dataset.date;
      if (S.mode !== 'day') { S.mode = 'day'; store.set(KEYS.mode, 'day'); window.scrollTo(0, 0); }
      render();
    } else if (act === 'jump') {
      S.date = el.dataset.date;
      S.mode = 'day';
      store.set(KEYS.mode, 'day');
      S.scrollTo = Number(el.dataset.p);
      render();
    }
  });

  app.addEventListener('change', (e) => {
    if (e.target.matches('[data-action="only"]')) {
      S.only = e.target.checked;
      store.set(KEYS.only, S.only ? '1' : '0');
      app.querySelectorAll('.roster').forEach((r) => r.classList.toggle('only', S.only));
    }
  });

  app.addEventListener('submit', (e) => {
    if (!e.target.matches('[data-form="unlock"]')) return;
    e.preventDefault();
    const pw = e.target.querySelector('#pw').value;
    if (pw) tryUnlock(pw, false);
  });

  /* ---------- 시작 ---------- */
  paintSky();
  if (!window.ARCADE_DATA) {
    renderLock('데이터 파일(assets/data.enc.js)을 찾지 못했어요.', true);
  } else if (!(window.crypto && window.crypto.subtle)) {
    renderLock('이 주소에서는 잠금을 풀 수 없어요. https:// 주소로 접속해 주세요.', true);
  } else {
    const saved = store.get(KEYS.pw);
    if (saved) tryUnlock(saved, true);
    else renderLock();
  }
})();
