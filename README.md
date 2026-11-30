# 출결 아케이드

선생님이 이름을 검색하면 본인의 **3학년 수업과 수강생 명렬**이 나오고,
그 시간에 **수능 이후 프로그램**에 참여하는 학생을 표시해 주는 웹앱입니다.

- 학생 데이터는 선생님들께 따로 알려드린 비밀번호로 **암호화**되어 올라갑니다.
  (저장소가 공개라서 비밀번호는 코드나 이 문서 어디에도 적지 않습니다.)
- 원본 엑셀은 GitHub에 올라가지 않습니다 (`.gitignore`로 제외).

## 폴더 구조

```
수능이후출결/
├─ docs/                      ← GitHub Pages로 공개되는 웹앱 (이 폴더만 공개됨)
│  ├─ index.html
│  └─ assets/
│     ├─ app.js, style.css
│     ├─ data.enc.js          ← 암호화된 데이터 (build_data.py가 생성)
│     └─ fonts/               ← 에이투지체 WOFF2 + 라이선스(OFL.txt)
├─ tools/
│  ├─ build_data.py           ← 엑셀 → 암호화 데이터 만들기
│  └─ build_fonts.py          ← 폰트 TTF → WOFF2 (한 번만)
├─ 수강생명렬/                 ← 원본 (비공개)
├─ (26.2학기 확정)교사 주간 시간표.xlsx   ← 원본 (비공개)
└─ 수능이후프로그램 출결.xlsx              ← 원본 (비공개)
```

## GitHub Pages로 배포하기

1. GitHub에 새 저장소를 만들고 이 폴더를 올립니다.
   - **Git/GitHub Desktop 사용 시:** 폴더 전체를 올려도 `.gitignore` 때문에 엑셀은 빠집니다.
   - **GitHub 웹에서 파일을 끌어다 올릴 때:** `.gitignore`가 적용되지 않으니
     **`docs` 폴더만** 올려 주세요. 엑셀 파일과 `수강생명렬` 폴더는 절대 올리지 마세요.
2. 저장소의 **Settings → Pages** 에서
   - Source: **Deploy from a branch**
   - Branch: **main** / 폴더: **/docs** → Save
3. 1~2분 뒤 `https://<아이디>.github.io/<저장소이름>/` 주소로 접속할 수 있습니다.

## 데이터 갱신하기 (명단이 바뀌었을 때)

1. 엑셀 파일을 새 버전으로 바꿉니다. (파일 이름 규칙은 그대로 유지)
   - 수강생 명렬: `번호_교과명블록_교사명_교실(인원).xlsx`
   - 프로그램 명단: `수능이후프로그램 출결.xlsx`의 `학생명단출석부` 시트에
     `프로그램이름 출석부` 제목 아래로 학번·이름을 적으면 됩니다.
     시간표(`일자별 수업시간표`)의 프로그램 이름과 똑같이 적어야 연결됩니다.
2. 프로젝트 폴더에서 실행하고, 비밀번호를 묻으면 **지금 쓰는 비밀번호**를 입력합니다.

   ```powershell
   python tools/build_data.py
   ```

3. 실행 결과 리포트를 확인합니다.
   - `명단 미확정 프로그램`: 시간표에는 있는데 명단이 없는 프로그램
     (웹앱에 "명단 미확정 (윤*은 쌤 아직 일 안함)"으로 표시)
   - `[확인]`으로 시작하는 줄: 이름이 안 맞거나 연결이 안 된 항목
4. 새로 만들어진 `docs/assets/data.enc.js` 파일 하나만 GitHub에 올리면 반영됩니다.

처음 한 번 패키지 설치가 필요합니다.

```powershell
pip install openpyxl cryptography fonttools brotli
```

## 설정 바꾸기

- **비밀번호 변경:** `python tools/build_data.py`를 실행해 새 비밀번호를 입력하고,
  새 `data.enc.js`를 올린 뒤 선생님들께 새 비밀번호를 알려 주세요.
- **명단 미확정 문구:** `tools/build_data.py`의 `PENDING_NOTE`
- **시간표 약어 추가:** 새 과목이 생기면 `tools/build_data.py`의 `ABBR`에
  `"약어": "교과명"`을 추가
- **프로그램 이름 표기 차이:** `PROGRAM_ALIASES` (예: 티블렌딩 → 티블랜딩)
- **디자인(css/js)을 고쳤을 때:** `docs/index.html`의 `style.css?v=3`, `app.js?v=3` 숫자를
  하나 올려 주세요. 그래야 선생님들 브라우저에 남아 있는 옛 파일 대신 새 파일을 받아요.

## 내 컴퓨터에서 미리 보기

```powershell
python -m http.server 8765 --directory docs
```

브라우저에서 `http://localhost:8765` 로 접속합니다.

## 참고

- 숫자 4자리 비밀번호는 마음먹고 대입하면 금방 풀립니다. 보호를 강화하려면
  더 긴 비밀번호로 다시 빌드하세요.
- 브라우저에 비밀번호와 마지막으로 고른 선생님이 기억됩니다.
  공용 PC에서는 사용 후 오른쪽 위 **잠그기**를 눌러 주세요.
- 글꼴: 에이투지체 (SIL Open Font License 1.1) — `docs/assets/fonts/OFL.txt`
