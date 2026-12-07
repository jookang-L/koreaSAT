"""
수능 이후 출결 아케이드 - 데이터 빌드 스크립트

엑셀 원본(교사 주간 시간표, 수강생 명렬, 수능이후 프로그램 출결)을 읽어서
웹앱이 쓰는 암호화된 데이터 파일(docs/assets/data.enc.js)을 만듭니다.

사용법 (프로젝트 폴더에서):
    python tools/build_data.py        # 실행하면 웹앱 비밀번호를 물어봐요

비밀번호는 이 파일에 적지 마세요. 저장소가 공개라서 누구나 볼 수 있어요.

필요한 패키지: openpyxl, cryptography
    pip install openpyxl cryptography
"""

from __future__ import annotations

import argparse
import base64
import csv
import getpass
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import openpyxl
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROOT = Path(__file__).resolve().parent.parent
OUT_FILE = ROOT / "docs" / "assets" / "data.enc.js"

YEAR = 2026
PBKDF2_ITER = 250_000
PENDING_NOTE = "명단 미확정 (윤*은 쌤 아직 일 안함)"

# 시간표 약어 -> 수강생명렬 파일의 교과명
ABBR = {
    "화작": "화법과작문", "언매": "언어와매체", "심국": "심화국어", "고전": "고전읽기",
    "영회": "영어회화", "영독": "영어독해와작문", "영미": "영미문학읽기", "심영1": "심화영어독해Ⅰ",
    "경수": "경제수학", "심수1": "심화수학Ⅰ", "수탐": "수학과제탐구",
    "한지": "한국지리", "사문": "사회문화", "정법": "정치와법", "윤사": "윤리와사상",
    "동사": "동아시아사", "고윤": "고전과윤리", "현세": "현대세계의변화", "사탐": "사회문제탐구",
    "여지": "여행지리", "화학2": "화학Ⅱ", "생명2": "생명과학Ⅱ", "지구2": "지구과학Ⅱ",
    "생과": "생활과과학", "물실": "물리학실험", "화실": "화학실험", "생실": "생명과학실험",
    "체지": "체육지도법", "운건": "운동과건강", "인피": "인공지능과피지컬컴퓨팅",
    "인기": "인공지능기초", "공일": "공학일반", "가과": "가정과학", "한문2": "한문Ⅱ",
    "일문": "일본문화", "중문": "중국문화", "심리": "심리학", "교육": "교육학",
    "보건": "보건", "환경": "환경", "실경": "실용경제", "진로": "진로", "자율": "자율",
}

# 시간표에서 동명이인을 구분하려고 붙인 이름 -> (표시 이름, 구분 태그, 명렬 파일명에서 찾을 이름들)
TEACHER_OVERRIDES = {
    "김현정국": ("김현정", "국어", ["김현정국어", "김현정"]),
    "김현정영": ("김현정", "영어", ["김현정영어"]),
    "김대영역": ("김대영", "역사", ["김대영역사"]),
    "김대영체": ("김대영", "체육", ["김대영체육"]),
}

# 프로그램 이름 표기 차이 보정 (명단 쪽 표기 -> 시간표 쪽 표기)
PROGRAM_ALIASES = {
    "티블렌딩": "티블랜딩",
}

DAY_INDEX = {"월": 1, "화": 2, "수": 3, "목": 4, "금": 5}


def clean(v) -> str:
    if v is None:
        return ""
    return str(v).replace("_x000D_", "").replace("\r", "").strip()


def find_one(pattern: str, base: Path = ROOT) -> Path:
    hits = sorted(p for p in base.glob(pattern) if not p.name.startswith("~$"))
    if not hits:
        sys.exit(f"[오류] '{pattern}' 파일을 찾을 수 없어요 ({base})")
    if len(hits) > 1:
        print(f"[알림] '{pattern}'에 해당하는 파일이 여러 개라 첫 번째를 씁니다: {hits[0].name}")
    return hits[0]


# ---------------------------------------------------------------- 수강생 명렬
ROSTER_NAME_RE = re.compile(r"^(?P<subj>.+?)(?P<block>[A-G])(?P<sub>\d*)$")


def parse_rosters(folder: Path):
    rosters = []
    students = {}
    for path in sorted(folder.glob("*.xlsx"), key=lambda p: int(p.name.split("_")[0]) if p.name.split("_")[0].isdigit() else 9999):
        if path.name.startswith("~$"):
            continue
        parts = path.stem.split("_")
        if len(parts) < 4:
            print(f"[경고] 파일명 형식이 달라서 건너뜀: {path.name}")
            continue
        num, subjblock, teachers, room_part = parts[0], parts[1], "_".join(parts[2:-1]), parts[-1]
        m = ROSTER_NAME_RE.match(subjblock)
        if not m:
            print(f"[경고] 교과명/블록을 읽지 못해 건너뜀: {path.name}")
            continue
        rm = re.match(r"^(?P<room>.*)\((?P<n>\d+)명\)$", room_part)
        room = rm.group("room") if rm else room_part

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        ids = []
        header = None
        for row in ws.iter_rows(values_only=True):
            if header is None:
                header = [clean(v) for v in row]
                continue
            rec = dict(zip(header, row))
            try:
                grade, ban, no = int(rec["학년"]), int(rec["반"]), int(rec["번호"])
            except (KeyError, TypeError, ValueError):
                continue
            name = clean(rec.get("성명"))
            sid = grade * 10000 + ban * 100 + no
            ids.append(sid)
            students[sid] = name
        wb.close()
        rosters.append({
            "id": num,
            "subject": m.group("subj"),
            "block": m.group("block"),
            "sub": m.group("sub"),
            "teacherStr": teachers,
            "room": room,
            "students": sorted(set(ids)),
        })
    return rosters, students


# ---------------------------------------------------------------- 교사 시간표
def parse_timetable(path: Path):
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    # 2행: 요일(병합), 3행: 교시
    day_row, period_row = rows[1], rows[2]
    colmap = {}
    cur_day = None
    for ci in range(1, len(day_row)):
        d = clean(day_row[ci])
        if d in DAY_INDEX:
            cur_day = DAY_INDEX[d]
        p = period_row[ci]
        if cur_day and isinstance(p, (int, float)):
            colmap[ci] = (cur_day, int(p))
    teachers = []
    for row in rows[3:]:
        raw = clean(row[0])
        if not raw:
            continue
        key = re.sub(r"\(\s*\d+\s*\)$", "", raw).strip()
        cells = []
        for ci, (d, p) in colmap.items():
            v = clean(row[ci]) if ci < len(row) else ""
            if not v:
                continue
            lines = [x.strip() for x in v.split("\n") if x.strip()]
            room = lines[0]
            label = lines[1] if len(lines) > 1 else ""
            if not room.startswith("3"):
                continue  # 3학년 수업만
            if "_" in label:
                block, abbr = label.split("_", 1)
            else:
                block, abbr = "", label
            cells.append({"d": d, "p": p, "room": room, "block": block, "abbr": abbr, "label": label})
        teachers.append({"key": key, "cells": cells})
    return teachers


def teacher_keys(key: str):
    if key in TEACHER_OVERRIDES:
        return TEACHER_OVERRIDES[key][2]
    return [key]


def match_cells(teachers, rosters):
    problems = []
    for t in teachers:
        keys = teacher_keys(t["key"])
        for c in t["cells"]:
            subj = ABBR.get(c["abbr"])
            if not subj:
                problems.append(f"약어 '{c['abbr']}'를 모름: {t['key']} {c['room']} {c['label']}")
                c["roster"] = None
                continue
            cand = [r for r in rosters if r["subject"] == subj and (not c["block"] or r["block"] == c["block"])]
            if len(cand) > 1:
                by_t = [r for r in cand if any(k in r["teacherStr"] for k in keys)]
                if by_t:
                    cand = by_t
            if len(cand) > 1:
                by_room = [r for r in cand if r["room"] == c["room"]]
                if by_room:
                    cand = by_room
            if len(cand) == 1:
                c["roster"] = cand[0]["id"]
            else:
                c["roster"] = None
                ids = ", ".join(r["id"] for r in cand) or "없음"
                problems.append(f"명렬 연결 실패: {t['key']} {'월화수목금'[c['d']-1]}{c['p']} {c['room']} {c['label']} (후보: {ids})")
    return problems


# ---------------------------------------------------------------- 수능 이후 프로그램
DATE_RE = re.compile(r"(\d+)\s*월\s*(\d+)\s*일")


def norm_program(name: str) -> str:
    n = re.sub(r"\s+", "", name)
    for a, b in PROGRAM_ALIASES.items():
        n = n.replace(a, b)
    return n


def parse_schedule_rows(rows):
    """일자별 수업시간표 읽기. docs/assets/live.js 의 parseScheduleSheet 와 같은 규칙이에요.
    (한쪽을 고치면 다른 쪽도 같이 고쳐 주세요)"""
    pcols = {}
    schedule = []
    for raw in rows:
        cells = [clean(v) for v in raw]
        if not pcols:  # '1교시'… 가 적힌 머리글 줄 찾기
            for ci, h in enumerate(cells):
                m = re.match(r"(\d+)\s*교시", h)
                if m:
                    pcols[ci] = int(m.group(1))
            continue
        label = cells[0] if cells else ""
        m = DATE_RE.search(label)
        if not m:
            continue
        try:
            date = dt.date(YEAR, int(m.group(1)), int(m.group(2)))
        except ValueError:  # 없는 날짜
            continue
        periods = {}
        for ci, p in pcols.items():
            v = cells[ci] if ci < len(cells) else ""
            progs = [norm_program(x) for x in v.split("\n") if x.strip()]
            if progs:
                periods[str(p)] = progs
        schedule.append({
            "date": date.isoformat(),
            "label": label,
            "dow": date.isoweekday(),  # 1=월 ... 7=일
            "periods": periods,
        })
    schedule.sort(key=lambda s: s["date"])
    return schedule


def parse_program_schedule(wb):
    return parse_schedule_rows(wb["일자별 수업시간표"].iter_rows(values_only=True))


def expand_title(title: str):
    """'퍼스널컬러1,2,3' -> ['퍼스널컬러1', '퍼스널컬러2', '퍼스널컬러3']"""
    t = norm_program(title).rstrip(",")
    m = re.match(r"^(.*?)(\d+(?:,\d+)+)$", t)
    if m:
        return [m.group(1) + n for n in m.group(2).split(",") if n]
    return [t] if t else []


def to_sid(v):
    try:
        n = int(float(str(v).replace(" ", "")))
    except (TypeError, ValueError):
        return None
    return n if 10000 <= n <= 99999 else None


def parse_program_rows(rows):
    """학생명단출석부 읽기. docs/assets/live.js 의 parseRosterSheet 와 같은 규칙이에요.
    (한쪽을 고치면 다른 쪽도 같이 고쳐 주세요)"""
    programs = {}
    cur = []
    cols = {"no": 0, "sid": 1, "name": 2}
    for raw in rows:
        cells = [clean(v) for v in raw]
        first = next((c for c in cells[:5] if c), "")
        compact = re.sub(r"\s+", "", first)
        if compact.endswith("출석부"):
            cur = expand_title(compact[: -len("출석부")])
            for n in cur:
                programs.setdefault(n, {"students": [], "leaders": [], "names": {}})
            cols = {"no": 0, "sid": 1, "name": 2}
            continue
        if not cur:
            continue
        if "학번" in cells:
            hi = cells.index("학번")
            cols = {
                "sid": hi,
                "name": cells.index("이름") if "이름" in cells else hi + 1,
                "no": cells.index("순번") if "순번" in cells else 0,
            }
            continue
        get = lambda i: cells[i] if i < len(cells) else ""
        sid = to_sid(get(cols["sid"]))
        if sid is None:
            continue
        leader = re.sub(r"\s+", "", get(cols["no"])) == "담당자"
        for n in cur:
            p = programs[n]
            if sid not in p["students"]:
                p["students"].append(sid)
            if leader and sid not in p["leaders"]:
                p["leaders"].append(sid)
            p["names"][str(sid)] = get(cols["name"])
    return programs


def parse_program_rosters(wb):
    return parse_program_rows(wb["학생명단출석부"].iter_rows(values_only=True))


# ---------------------------------------------------------------- 실시간 시트 설정
LIVE_CONFIG = Path(__file__).resolve().parent / "live_sheet.json"


def load_live_config():
    """tools/live_sheet.json (GitHub에 안 올라감) -> 웹앱이 읽을 시트 CSV 주소.
    주소는 암호화된 데이터 안에만 들어가서 비밀번호를 아는 사람만 알 수 있어요.
    gid = 학생명단출석부 탭, schedule_gid = 일자별 수업시간표 탭(없으면 시간표는 실시간 아님)."""
    if not LIVE_CONFIG.exists():
        return None
    cfg = json.loads(LIVE_CONFIG.read_text(encoding="utf-8"))
    sheet_id, gid = cfg.get("sheet_id"), cfg.get("gid")
    if not sheet_id or gid in (None, ""):
        sys.exit("[오류] tools/live_sheet.json 에 sheet_id 와 gid 가 있어야 해요")
    csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid="
    live = {"url": f"{csv_url}{gid}"}
    if cfg.get("schedule_gid") not in (None, ""):
        live["scheduleUrl"] = f"{csv_url}{cfg['schedule_gid']}"
    return live


def fetch_csv(url: str):
    with urllib.request.urlopen(url, timeout=20) as res:
        if "text/csv" not in (res.headers.get("content-type") or ""):
            raise ValueError("CSV가 아닌 응답이에요 (공유 설정 확인)")
        return list(csv.reader(io.StringIO(res.read().decode("utf-8-sig"), newline="")))


def read_live(live: dict, schedule, programs):
    """올리는 저장본도 지금 시트 내용으로 만든다. 못 읽으면 로컬 엑셀 내용을 그대로 쓴다."""
    try:
        new_programs = parse_program_rows(fetch_csv(live["url"]))
        if not any(p["students"] for p in new_programs.values()):
            raise ValueError("명단 탭에서 명단을 찾지 못했어요")
        new_schedule = schedule
        if live.get("scheduleUrl"):
            new_schedule = parse_schedule_rows(fetch_csv(live["scheduleUrl"]))
            if not any(s["periods"] for s in new_schedule):
                raise ValueError("시간표 탭에서 일정을 찾지 못했어요")
    except (OSError, ValueError) as e:
        print(f"[확인] 구글 시트를 못 읽어서 로컬 엑셀로 저장본을 만들어요: {e}")
        return schedule, programs
    print("· 프로그램 시간표·명단 저장본: 지금 구글 시트 내용으로 만들어요")
    return new_schedule, new_programs


# ---------------------------------------------------------------- 암호화
def encrypt(payload: dict, password: str) -> dict:
    plain = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    salt = os.urandom(16)
    iv = os.urandom(12)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=PBKDF2_ITER)
    key = kdf.derive(password.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, plain, None)
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"v": 1, "iter": PBKDF2_ITER, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct)}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="수능 이후 출결 아케이드 데이터 빌드")
    ap.add_argument("--password", help="웹앱 입장 비밀번호 (생략하면 실행할 때 물어봐요)")
    ap.add_argument("--dump-json", help="검증용 평문 JSON을 저장할 경로 (공개 폴더에 두지 마세요)")
    args = ap.parse_args()

    password = args.password or os.environ.get("ARCADE_PASSWORD")
    if not password:
        password = getpass.getpass("웹앱 비밀번호를 입력하세요 (화면에 안 보여요): ")
        if getpass.getpass("한 번 더 입력하세요: ") != password:
            sys.exit("[오류] 두 번 입력한 비밀번호가 달라요.")
    if not password:
        sys.exit("[오류] 비밀번호가 비어 있어요.")

    timetable_path = find_one("*교사*주간*시간표*.xlsx")
    program_path = find_one("수능이후*프로그램*출결*.xlsx")
    roster_dir = ROOT / "수강생명렬"
    if not roster_dir.is_dir():
        sys.exit(f"[오류] 수강생명렬 폴더가 없어요: {roster_dir}")

    print(f"· 시간표: {timetable_path.name}")
    print(f"· 프로그램: {program_path.name}")
    print(f"· 수강생명렬: {roster_dir.name}/")

    rosters, students = parse_rosters(roster_dir)
    teachers = parse_timetable(timetable_path)
    problems = match_cells(teachers, rosters)

    pwb = openpyxl.load_workbook(program_path, data_only=True)
    schedule = parse_program_schedule(pwb)
    programs = parse_program_rosters(pwb)
    live = load_live_config()
    if live:
        schedule, programs = read_live(live, schedule, programs)

    # 학번-이름 점검 (프로그램 명단의 이름 vs 수강 명렬의 이름)
    name_issues = defaultdict(list)
    for pname, prog in programs.items():
        for sid, name in prog.get("names", {}).items():
            real = students.get(int(sid))
            if real is None:
                name_issues[(int(sid), name, "3학년 수강 명렬에 없는 학번")].append(pname)
            elif name and name != real:
                name_issues[(int(sid), name, f"수강 명렬에는 '{real}'")].append(pname)

    # 프로그램 명단에만 있는 학생 이름도 보관
    for prog in programs.values():
        for sid, name in prog.pop("names", {}).items():
            students.setdefault(int(sid), name)

    # 시간표에 나오는 프로그램 vs 명단
    scheduled = sorted({p for s in schedule for ps in s["periods"].values() for p in ps})
    pending = [p for p in scheduled if p not in programs or not programs[p]["students"]]
    unused = [p for p in programs if p not in scheduled]

    # 교사 정리
    roster_by_id = {r["id"]: r for r in rosters}
    used_rosters = set()
    teacher_out = []
    roster_teachers = defaultdict(set)
    for t in teachers:
        for c in t["cells"]:
            if c.get("roster"):
                roster_teachers[c["roster"]].add(t["key"])
    for t in teachers:
        name, tag, _ = TEACHER_OVERRIDES.get(t["key"], (t["key"], "", None))
        slots = []
        for c in sorted(t["cells"], key=lambda c: (c["d"], c["p"])):
            if c.get("roster"):
                used_rosters.add(c["roster"])
            slots.append({"d": c["d"], "p": c["p"], "room": c["room"], "label": c["label"], "r": c.get("roster")})
        teacher_out.append({"key": t["key"], "name": name, "tag": tag, "slots": slots})

    def display_name(key):
        n, tag, _ = TEACHER_OVERRIDES.get(key, (key, "", None))
        return f"{n}({tag})" if tag else n

    roster_out = {}
    for r in rosters:
        roster_out[r["id"]] = {
            "subject": r["subject"],
            "block": r["block"] + r["sub"],
            "room": r["room"],
            "teachers": sorted(display_name(k) for k in roster_teachers.get(r["id"], [])) or [r["teacherStr"]],
            "students": r["students"],
        }

    now = dt.datetime.now()
    payload = {
        "generatedAt": now.strftime("%Y-%m-%d %H:%M"),
        "generatedAtMs": int(now.timestamp() * 1000),
        "live": live,
        "year": YEAR,
        "aliases": PROGRAM_ALIASES,
        "pendingNote": PENDING_NOTE,
        "students": {str(k): v for k, v in sorted(students.items())},
        "rosters": roster_out,
        "teachers": teacher_out,
        "programs": {k: v for k, v in programs.items() if v["students"]},
        "pending": pending,
        "schedule": schedule,
    }

    # ---------- 리포트
    print()
    print(f"교사 {len(teacher_out)}명 (3학년 수업 있는 교사 {sum(1 for t in teacher_out if t['slots'])}명)")
    print(f"수강 명렬 {len(rosters)}개 / 시간표와 연결된 명렬 {len(used_rosters)}개")
    print(f"프로그램 날짜 {len(schedule)}일 / 명단 있는 프로그램 {len(payload['programs'])}개")
    if pending:
        print(f"명단 미확정 프로그램 {len(pending)}개: {', '.join(pending)}")
    if unused:
        print(f"[확인] 명단은 있는데 시간표에 없는 프로그램: {', '.join(unused)}")
    unlinked = [r for r in rosters if r["id"] not in used_rosters]
    if unlinked:
        print("[확인] 시간표와 연결되지 않은 명렬:")
        for r in unlinked:
            print(f"   - {r['id']}_{r['subject']}{r['block']}{r['sub']}_{r['teacherStr']}_{r['room']} ({len(r['students'])}명)")
    if name_issues:
        print("[확인] 학번과 이름이 안 맞는 학생 (화면에는 수강 명렬의 이름이 나와요):")
        for (sid, name, why), progs in sorted(name_issues.items()):
            print(f"   - {sid} '{name}': {why} ({', '.join(progs)})")
    print(f"실시간 명단: {'구글 시트 연결됨 (tools/live_sheet.json)' if live else '사용 안 함 (저장된 명단만 표시)'}")
    print(f"실시간 시간표: {'구글 시트 연결됨' if live and live.get('scheduleUrl') else '사용 안 함 (저장된 시간표만 표시)'}")
    if problems:
        print("[확인] 시간표 연결 문제:")
        for p in problems:
            print("   - " + p)

    if args.dump_json:
        Path(args.dump_json).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n평문 JSON 저장: {args.dump_json}")

    enc = encrypt(payload, password)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(
        "/* 자동 생성 파일: tools/build_data.py 로 다시 만드세요. 학생 정보는 암호화되어 있습니다. */\n"
        f"window.ARCADE_DATA = {json.dumps(enc)};\n",
        encoding="utf-8",
    )
    size_kb = OUT_FILE.stat().st_size / 1024
    print(f"\n완료! {OUT_FILE.relative_to(ROOT)} ({size_kb:.0f} KB) 생성")


if __name__ == "__main__":
    main()
