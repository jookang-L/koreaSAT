"""
에이투지체 TTF -> 웹용 WOFF2 변환 (한 번만 실행하면 됩니다)

    python tools/build_fonts.py

필요한 패키지: fonttools, brotli   (pip install fonttools brotli)
에이투지체는 SIL Open Font License 1.1 로 배포되어 웹 게시가 가능합니다.
"""

import os
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
OUT = ROOT / "docs" / "assets" / "fonts"

FONTS = {
    "에이투지체-3Light.ttf": "a2z-300.woff2",
    "에이투지체-5Medium.ttf": "a2z-500.woff2",
    "에이투지체-7Bold.ttf": "a2z-700.woff2",
    "에이투지체-8ExtraBold.ttf": "a2z-800.woff2",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for src_name, out_name in FONTS.items():
        src = SRC / src_name
        if not src.exists():
            print(f"[건너뜀] {src} 가 없어요")
            continue
        font = TTFont(src)
        font.flavor = "woff2"
        font.save(OUT / out_name)
        print(f"{src_name} -> {out_name} ({(OUT / out_name).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
