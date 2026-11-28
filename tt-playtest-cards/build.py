#!/usr/bin/env python3
"""トリックテイキング用テストプレイカード PDF ジェネレーター

使い方:
    python3 build.py deck.yaml            # deck.yaml と同じ場所に <出力名>.pdf を作成
    python3 build.py deck.yaml --html     # 確認用に HTML も残す

必要なもの: Python3, jinja2, pyyaml, Chrome/Chromium（playwright があれば優先使用）
"""
import argparse, csv, html, os, shutil, subprocess, sys, tempfile
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

HERE = Path(__file__).resolve().parent

# 用紙と並べ方のプリセット（mm）
PRESETS = {
    # 現行の Google スライド版に近い：A4横・5列×2段。ブリッジサイズでスリーブにも入る
    "bridge-a4-10": dict(paper="A4", orientation="landscape", card_w=56, card_h=87, cols=5, rows=2),
    # 現行スライドとほぼ同寸（59.4×85）。紙端ギリギリなので家庭用プリンターでは端が欠けることあり
    "slides-a4-10": dict(paper="A4", orientation="landscape", card_w=57, card_h=85, cols=5, rows=2),
    # ポーカーサイズ：A4縦・3×3
    "poker-a4-9": dict(paper="A4", orientation="portrait", card_w=63, card_h=88, cols=3, rows=3),
    # ブリッジサイズ：A4縦・3×3（余白広め、切りやすい）
    "bridge-a4-9": dict(paper="A4", orientation="portrait", card_w=56, card_h=87, cols=3, rows=3),
}
PAPER = {"A4": (210, 297), "Letter": (215.9, 279.4)}


def load_cards(csv_path: Path):
    cards = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            if not any(row.values()) or row.get("id", "").startswith("#"):
                continue
            n = int(row.get("count") or 1)
            for i in range(n):
                cards.append(dict(row, copy_no=i + 1, copies=n))
    return cards


def resolve_icon(card, base: Path):
    icon = card.get("icon", "")
    if icon and Path(icon).suffix.lower() in {".png", ".jpg", ".jpeg", ".svg", ".webp"}:
        p = (base / icon).resolve()
        if p.exists():
            return {"kind": "image", "src": p.as_uri()}
        return {"kind": "text", "text": f"画像なし: {icon}"}
    if icon:
        return {"kind": "text", "text": icon}
    return {"kind": "none"}


def chunk(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def html_to_pdf(html_path: Path, pdf_path: Path):
    chrome = next((shutil.which(c) for c in
                   ["google-chrome", "chromium", "chromium-browser", "chrome"] if shutil.which(c)), None)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            kw = {"executable_path": chrome} if chrome else {}
            b = p.chromium.launch(**kw)
            pg = b.new_page()
            pg.goto(html_path.as_uri(), wait_until="networkidle")
            pg.pdf(path=str(pdf_path), prefer_css_page_size=True, print_background=True)
            b.close()
            return
    except Exception as e:  # playwright が無い/失敗 → Chrome CLI
        if not chrome:
            sys.exit(f"PDF 変換に失敗しました（Chrome が見つかりません）: {e}")
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                    "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
                    html_path.as_uri()], check=True, capture_output=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--html", action="store_true", help="確認用 HTML も出力")
    ap.add_argument("--only", help="この id のカードだけ出力（カンマ区切り）")
    a = ap.parse_args()

    cfg_path = Path(a.config).resolve()
    base = cfg_path.parent
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    layout = dict(PRESETS[cfg.get("layout", "bridge-a4-10")])
    layout.update(cfg.get("layout_override", {}) or {})
    pw, ph = PAPER[layout["paper"]]
    if layout["orientation"] == "landscape":
        pw, ph = ph, pw
    grid_w, grid_h = layout["card_w"] * layout["cols"], layout["card_h"] * layout["rows"]
    if grid_w > pw or grid_h > ph:
        sys.exit(f"カードが用紙に収まりません: {grid_w}x{grid_h}mm > {pw}x{ph}mm")
    layout.update(page_w=pw, page_h=ph, margin_x=(pw - grid_w) / 2, margin_y=(ph - grid_h) / 2)

    suits = cfg.get("suits", {}) or {}
    cards = load_cards(base / cfg.get("cards", "cards.csv"))
    if a.only:
        keep = {s.strip() for s in a.only.split(",")}
        cards = [c for c in cards if c.get("id") in keep]
    for c in cards:
        s = suits.get(c.get("suit", ""), {})
        c["suit_symbol"] = s.get("symbol", c.get("suit", ""))
        c["suit_color"] = s.get("color", "#222")
        c["suit_label"] = s.get("label", c.get("suit", ""))
        c["icon_info"] = resolve_icon(c, base)
        c["text_html"] = html.escape(c.get("text", "")).replace("\\n", "<br>").replace("\n", "<br>")

    per_page = layout["cols"] * layout["rows"]
    pages = chunk(cards, per_page)
    back = cfg.get("back", {}) or {}
    # 両面印刷時の裏面の並び。columns＝左右反転（紙を横にめくる）、rows＝上下反転（紙を縦にめくる）
    mirror = back.get("mirror", "columns")

    def back_page(front):
        slots = front + [None] * (per_page - len(front))
        rows = chunk(slots, layout["cols"])
        # 両面印刷で裏が表の真裏に来るよう並びを反転
        rows = [list(reversed(r)) for r in rows] if mirror == "columns" else list(reversed(rows))
        return [c for r in rows for c in r]

    sheets = []
    for pg in pages:
        sheets.append({"side": "front", "cards": pg + [None] * (per_page - len(pg))})
        if back.get("enabled"):
            sheets.append({"side": "back", "cards": back_page(pg)})

    tpl_dir = base / cfg.get("template", "template")
    if not tpl_dir.exists():
        tpl_dir = HERE / "template"
    env = Environment(loader=FileSystemLoader(str(tpl_dir)), autoescape=select_autoescape(["html", "j2"]))
    font_dir = (HERE / "fonts").as_uri()
    out_html = env.get_template("sheet.html.j2").render(
        deck=cfg, layout=layout, sheets=sheets, back=back, font_dir=font_dir,
        css=(tpl_dir / "style.css").read_text(encoding="utf-8"))

    out_pdf = base / f"{cfg.get('output', cfg.get('title', 'cards'))}.pdf"
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "sheet.html"
        hp.write_text(out_html, encoding="utf-8")
        html_to_pdf(hp, out_pdf)
    if a.html:
        (base / f"{out_pdf.stem}.html").write_text(out_html, encoding="utf-8")
    print(f"OK: {out_pdf}  （{len(cards)}枚 / {len(pages)}シート{' + 裏面' if back.get('enabled') else ''}）")


if __name__ == "__main__":
    main()
