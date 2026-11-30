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
import getpass
import datetime as dt
import json
import os
import re
import sys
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


def parse_program_schedule(wb):
    ws = wb["일자별 수업시간표"]
    rows = list(ws.iter_rows(values_only=True))
    header = [clean(v) for v in rows[0]]
    pcols = {}
    for ci, h in enumerate(header):
        m = re.match(r"(\d+)\s*교시", h)
        if m:
            pcols[ci] = int(m.group(1))
    schedule = []
    for row in rows[1:]:
        label = clean(row[0])
        m = DATE_RE.search(label)
        if not m:
            continue
        month, day = int(m.group(1)), int(m.group(2))
        date = dt.date(YEAR, month, day)
        periods = {}
        for ci, p in pcols.items():
            v = clean(row[ci]) if ci < len(row) else ""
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


def parse_program_rosters(wb):
    ws = wb["학생명단출석부"]
    programs = {}
    current = None
    for row in ws.iter_rows(values_only=True):
        a = clean(row[0]) if row else ""
        if a.endswith("출석부"):
            current = norm_program(a[: -len("출석부")])
            programs[current] = {"students": [], "leaders": []}
            continue
        if current is None or len(row) < 3:
            continue
        sid, name = row[1], clean(row[2])
        try:
            sid = int(sid)
        except (TypeError, ValueError):
            continue
        if sid < 10000:
            continue
        entry = programs[current]
        if a == "담당자":
            entry["leaders"].append(sid)
        if sid not in entry["students"]:
            entry["students"].append(sid)
        entry.setdefault("names", {})[str(sid)] = name
    return programs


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

    payload = {
        "generatedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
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
    all_roster_ids = {sid for r in rosters for sid in r["students"]}
    missing = sorted({sid for p in programs.values() for sid in p["students"] if sid not in all_roster_ids})
    if missing:
        print(f"[확인] 프로그램 명단에는 있지만 3학년 수강 명렬 어디에도 없는 학번: {', '.join(map(str, missing))}")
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
