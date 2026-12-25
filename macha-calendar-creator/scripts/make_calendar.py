#!/usr/bin/env python3
"""macha calendar: 年月を指定して A3 の PDF カレンダーを作る。

  make_calendar.py 2027-01
  make_calendar.py 2027-01:2027-12                 # 1ファイル12ページ
  make_calendar.py 2027-04 --photo sakura.jpg      # 背景に写真（全面）
  make_calendar.py 2027-04 --photo a.jpg --layout photo-top   # A3縦、上に写真

必要: reportlab fonttools pillow numpy（HEIC は pillow-heif も）
"""
import argparse, calendar, io, re, sys
from pathlib import Path

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageCms, ImageOps
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

MM = 72 / 25.4
A3_SHORT, A3_LONG = 297 * MM, 420 * MM
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

# ---- 元デザイン（959.76 x 540 pt）の実測値。y は上端からベースラインまで ----
REF_W, REF_H = 959.76, 540.0
COL_X = [51.0, 179.48, 307.99, 436.47, 564.98, 693.46, 821.97]
TITLE_X, TITLE_Y, TITLE_SIZE = 570.79, 47.42, 36.0
HEAD_Y, ROW_PITCH = 147.8, 72.12
BODY_SIZE = 84.0             # 元は 54。列・行の空きを詰めるため、位置は変えず文字を拡大
KERN = {("1", "1"): -0.076}  # 元デザインで詰まっている組だけ（em）
BODY_GAP = 0.02              # 曜日・日付: 2桁の数字のインク同士のすき間（em）
PHOTO_TOP_RATIO = 0.5       # photo-top で写真が占める高さ

MONTHS = ("January February March April May June July August September "
          "October November December").split()


# ---------------------------------------------------------------- font
def _names(f):
    n = f["name"]
    return n.getDebugName(1) or "", n.getDebugName(2) or "", n.getDebugName(4) or ""


def load_font(path):
    """ファイルから Bold を返す。無ければ None。"""
    path = Path(path)
    fonts = (TTCollection(str(path)).fonts if path.suffix.lower() in (".ttc", ".otc")
             else [TTFont(str(path))])
    for f in fonts:
        style = (f["name"].getDebugName(17) or _names(f)[1]).lower()
        if style == "bold":
            return f
    return None


def find_font(explicit):
    if explicit:
        f = load_font(explicit)
        if f is None:
            sys.exit(f"{explicit} に Bold が入っていません")
        return f
    cands = [p for p in sorted(FONT_DIR.iterdir())
             if p.name.lower().startswith("helvetica")
             and p.suffix.lower() in (".ttf", ".otf", ".ttc")]
    cands += [Path("/System/Library/Fonts/Helvetica.ttc")]
    for p in cands:
        f = load_font(p) if p.exists() else None
        if f is None:
            continue
        # 名前だけ Helvetica で中身が Arial のファイルは使わない
        if "helvetica" in " ".join(_names(f)).lower():
            return f
        print(f"注意: {p.name} の中身は {_names(f)[2]} なので使いません")
    return load_font(FONT_DIR / "texgyreheros-bold.otf")


class PathPen(BasePen):
    """グリフの輪郭を PDF のパスへ流す（2次曲線は BasePen が3次に変換）。"""
    def __init__(self, gs, path, x, y, k):
        super().__init__(gs)
        self.p, self.x, self.y, self.k = path, x, y, k

    def _t(self, pt):
        return self.x + pt[0] * self.k, self.y + pt[1] * self.k

    def _moveTo(self, a): self.p.moveTo(*self._t(a))
    def _lineTo(self, a): self.p.lineTo(*self._t(a))
    def _curveToOne(self, a, b, c): self.p.curveTo(*self._t(a), *self._t(b), *self._t(c))
    def _closePath(self): self.p.close()


class Type:
    def __init__(self, font, gap=None):
        self.gap = gap  # None: フォント本来の字送り / 数値: インク間のすき間を一定に
        self.gs, self.cmap = font.getGlyphSet(), font.getBestCmap()
        self.upm, self.label = font["head"].unitsPerEm, _names(font)[2]

    def ink(self, g):
        pen = BoundsPen(self.gs)
        g.draw(pen)
        return pen.bounds[0] / self.upm, pen.bounds[2] / self.upm

    def layout(self, s, size):
        x, out = 0.0, []
        for i, ch in enumerate(s):
            g = self.gs[self.cmap[ord(ch)]]
            if i and self.gap is None:
                x += KERN.get((s[i - 1], ch), 0) * size
            elif i:
                prev, px = out[-1]
                x = px + (self.ink(prev)[1] + self.gap - self.ink(g)[0]) * size
            out.append((g, x))
            x += g.width * size / self.upm
        return out, x

    def draw(self, c, s, x, y, size):
        path = c.beginPath()
        for g, dx in self.layout(s, size)[0]:
            g.draw(PathPen(self.gs, path, x + dx, y, size / self.upm))
        c.drawPath(path, stroke=0, fill=1, fillMode=1)


# ---------------------------------------------------------------- layout
def place(year, month, W, H, block_top, block_h):
    """[(文字列, x, y(下から), size)]。先頭が年月、残りが曜日と日付。文字は幅に、縦位置は高さに比例させる。"""
    k, v = W / REF_W, block_h / REF_H
    Y = lambda ref: H - block_top - ref * v
    items = [(f"{year} {MONTHS[month - 1]}", TITLE_X * k, Y(TITLE_Y), TITLE_SIZE * k)]
    items += [(d, x * k, Y(HEAD_Y), BODY_SIZE * k) for d, x in zip("MTWTFSS", COL_X)]
    weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
    # 4・5週の月は元の行間のまま。6週の月だけ行間を詰め、最終行の位置を揃える
    pitch = ROW_PITCH * 5 / max(5, len(weeks))
    for r, week in enumerate(weeks, 1):
        items += [(str(d), x * k, Y(HEAD_Y + pitch * r), BODY_SIZE * k)
                  for d, x in zip(week, COL_X) if d]
    return items


# ---------------------------------------------------------------- photo
def open_photo(path):
    if Path(path).suffix.lower() in (".heic", ".heif"):
        try:
            import pillow_heif
        except ImportError:
            sys.exit("HEIC を読むには: pip install pillow-heif --break-system-packages")
        pillow_heif.register_heif_opener()
    im = Image.open(path)
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(bg, im).convert("RGB")
    if icc:
        try:
            im = ImageCms.profileToProfile(
                im, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"), outputMode="RGB")
        except ImageCms.PyCMSError:
            pass
    return im.convert("RGB")


def cover(im, w, h, focus):
    """w:h に合わせて切り抜く。focus は残したい点（0-1, 左上原点）。"""
    iw, ih = im.size
    s = min(iw / w, ih / h)
    cw, ch = w * s, h * s
    x = min(max(focus[0] * iw - cw / 2, 0), iw - cw)
    y = min(max(focus[1] * ih - ch / 2, 0), ih - ch)
    im = im.crop((round(x), round(y), round(x + cw), round(y + ch)))
    limit = round(w / 72 * 350)
    if im.width > limit:
        im = im.resize((limit, round(limit * h / w)), Image.LANCZOS)
    return im


def contrasts(im, items, faces, W, H, bleed):
    """{色: (最悪コントラスト比, その文字, 全文字の対数平均)}。
    色は平均で選び（一か所の明るい点に引きずられない）、警告は最悪値で出す。"""
    sm = im.resize((1200, round(1200 * im.height / im.width)), Image.BOX)
    a = np.asarray(sm, dtype=np.float32) / 255
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    lum = a @ np.array([.2126, .7152, .0722], np.float32)
    k = 1200 / (W + 2 * bleed)
    found = {"black": [], "white": []}
    for i, (s, x, y, size) in enumerate(items):
        typ = faces[i > 0]
        x0, x1 = x + bleed, x + bleed + typ.layout(s, size)[1]
        y0, y1 = H + bleed - y - .73 * size, H + bleed - y
        box = lum[int(y0 * k):int(y1 * k) + 1, int(x0 * k):int(x1 * k) + 1]
        lo, hi = np.percentile(box, [10, 90])
        found["black"].append(((lo + .05) / .05, s))
        found["white"].append((1.05 / (hi + .05), s))
    return {n: (*min(v), float(np.mean(np.log([r for r, _ in v])))) for n, v in found.items()}


# ---------------------------------------------------------------- main
def parse_months(s):
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(?::(\d{4})-(\d{1,2}))?", s)
    if not m:
        sys.exit("年月は 2027-01 または 2027-01:2027-12 の形で指定してください")
    y0, m0 = int(m[1]), int(m[2])
    y1, m1 = (int(m[3]), int(m[4])) if m[3] else (y0, m0)
    if not (1 <= m0 <= 12 and 1 <= m1 <= 12) or (y1, m1) < (y0, m0):
        sys.exit("年月の指定が正しくありません")
    return [(n // 12, n % 12 + 1) for n in range(y0 * 12 + m0 - 1, y1 * 12 + m1)]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("months", help="2027-01 または 2027-01:2027-12")
    ap.add_argument("-o", "--output")
    ap.add_argument("--photo")
    ap.add_argument("--layout", choices=["background", "photo-top"], default="background")
    ap.add_argument("--focus", default="0.5,0.5", help="切り抜きで残す中心 x,y（0-1）")
    ap.add_argument("--text", choices=["auto", "black", "white"], default="auto")
    ap.add_argument("--veil", type=float, default=0,
                    help="写真に重ねる膜の濃さ 0-1（黒文字なら白、白文字なら黒）")
    ap.add_argument("--bleed", type=float, default=0, help="塗り足し mm（入稿用は 3）")
    ap.add_argument("--font", help="Helvetica Bold のフォントファイル")
    ap.add_argument("--gap", type=float, default=BODY_GAP,
                    help="2桁の数字のすき間（em、既定 %(default)s。小さいほど詰まる）")
    a = ap.parse_args()

    months = parse_months(a.months)
    if a.photo and len(months) > 1:
        sys.exit("写真は月ごとに指定してください（1か月ずつ実行）")
    if a.layout == "photo-top" and not a.photo:
        sys.exit("photo-top には --photo が必要です")
    if not 0 <= a.veil <= 1:
        sys.exit("--veil は 0〜1 で指定してください")
    try:
        focus = tuple(float(v) for v in a.focus.split(","))
        assert len(focus) == 2 and all(0 <= v <= 1 for v in focus)
    except (ValueError, AssertionError):
        sys.exit("--focus は 0.5,0.3 のように 0〜1 の2つの数で指定してください")

    font = find_font(a.font)
    faces = (Type(font), Type(font, a.gap))  # 年月は通常の字送り、曜日・日付は詰め組み
    top = a.layout == "photo-top"
    W, H = (A3_SHORT, A3_LONG) if top else (A3_LONG, A3_SHORT)
    b = a.bleed * MM
    label = "%d-%02d" % months[0] + ("_%d-%02d" % months[-1] if len(months) > 1 else "")
    out = a.output or f"macha-calendar-{label}.pdf"

    c = canvas.Canvas(out, pagesize=(W + 2 * b, H + 2 * b))
    c.setTitle(f"macha calendar {label}")
    photo = open_photo(a.photo) if a.photo else None
    for y, m in months:
        if b:
            c.setTrimBox((b, b, W + b, H + b))
            c.setBleedBox((0, 0, W + 2 * b, H + 2 * b))
        c.translate(b, b)
        ph = H * PHOTO_TOP_RATIO
        items = place(y, m, W, H, ph, H - ph) if top else place(y, m, W, H, 0, H)
        color = "black" if a.text == "auto" else a.text
        if photo:
            bw, bh = W + 2 * b, (ph + b if top else H + 2 * b)
            im = cover(photo, bw, bh, focus)
            dpi = im.width / (bw / 72)
            print(f"写真の解像度: A3で約 {dpi:.0f} dpi" + ("（150未満: 粗く見える可能性）" if dpi < 150 else ""))
            if not top:
                if a.text == "auto":
                    w = contrasts(im, items, faces, W, H, b)
                    color = max(w, key=lambda n: w[n][2])
                if a.veil:
                    im = Image.blend(im, Image.new("RGB", im.size, "white" if color == "black" else "black"), a.veil)
                r, where, _ = contrasts(im, items, faces, W, H, b)[color]
                print(f"文字色: {color} / 最も読みにくい文字「{where}」のコントラスト {r:.1f}:1"
                      + ("（3未満: --veil や --focus の調整を検討）" if r < 3 else ""))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=95, subsampling=0)
            buf.seek(0)
            c.drawImage(ImageReader(buf), -b, H + b - bh, bw, bh)
        c.setFillGray(0 if color == "black" else 1)
        for i, (s, x, yy, size) in enumerate(items):
            faces[i > 0].draw(c, s, x, yy, size)
        c.showPage()
    c.save()
    print(f"フォント: {faces[0].label}（アウトライン化）")
    print(f"保存: {out}")


if __name__ == "__main__":
    main()
