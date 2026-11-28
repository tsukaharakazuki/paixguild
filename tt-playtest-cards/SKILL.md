---
name: tt-playtest-cards
description: トリックテイキング等のテストプレイ用カードを、カードリスト（CSV）から家庭用プリンター向けPDF（カットライン・裏面付き）に出力する。
---

# テストプレイカード作成（tt-playtest-cards）

このフォルダ一式（`build.py`・`template/`・`fonts/`・`sample/`）を使い、
カードリスト（CSV）＋デッキ設定（deck.yaml）＋デザインテンプレート（HTML/CSS）から、家庭用プリンターで印刷できるPDFを作る。
標準は **A4横・5列×2段＝10枚／枚、56×87mm（ブリッジサイズ）**。

## 手順

1. **準備**
   - 依存：`pip install --break-system-packages jinja2 pyyaml`（未導入なら）。PDF化は Chrome/Chromium（playwright があれば使う）。
   - ゲームごとに作業フォルダを作り、`sample/deck.yaml` と `sample/cards.csv` をコピーして編集する。
   - そのゲーム専用の見た目にしたいときだけ `template/` も作業フォルダにコピーし、deck.yaml の `template:` で指す（無ければこのフォルダの標準テンプレートが使われる）。
   - ユーザーのPCのフォルダに既存の `deck.yaml`／`cards.csv`／`template/` があれば、それを優先して使う。

2. **カードの中身を決める**
   ユーザーの指示（「4スート×1〜13、切り札2枚」など）、貼られた表、添付CSV/スプレッドシートから `cards.csv` を作る。
   列：`id, suit, rank, name, points, text, icon, count`
   - `id`：カード固有ID（例 R01）。重複させない。`#` で始まる行は無視される。
   - `suit`：deck.yaml の `suits` のキー。`rank`：角に出る数字/文字。
   - `name`：カード名（任意、上部中央）。`points`：得点（任意、バッジ表示）。`text`：効果テキスト（任意）。
   - `icon`：画像ファイルのパス（png/jpg/svg、deck.yaml からの相対）→画像を表示／文字→グレー枠に文字を表示／空→大きなスート記号。
   - `count`：同じカードの枚数（既定1）。
   ゲーム名・版数・スート（記号と色）が不明なら一度だけまとめて聞く。答えが無ければサンプル設定を流用して進める。

3. **deck.yaml を書く**（`sample/deck.yaml` を基に `title`・`version`・`output`・`suits`・`back` を設定）。
   - スート記号はモノクロ印刷でも区別できるよう全部変える（★●▲■♛ など）。
   - 版を上げるたびに `version` と `output` を更新（カード下部に「ゲーム名 版 · #ID」が入り、旧版と混ざっても見分けられる）。

4. **ビルド**：`python3 <このフォルダ>/build.py path/to/deck.yaml`
   一部だけ刷り直すとき：`--only R01,B05`。確認用HTMLも欲しいとき：`--html`。

5. **確認**：`pdftoppm -r 80 -png -f 1 -l 1 出力.pdf /tmp/chk` で1ページ目と、テキスト・名前の入ったカードを含むページを画像化して目で見る。
   チェック：文字のはみ出し／重なり、IDの重複、枚数（ビルド結果の「N枚」とユーザーの想定）、裏面の有無。

6. **渡す**：PDFをユーザーに渡す（ユーザーのフォルダが接続されていれば、そこにも書き出す）。
   印刷の注意を一言添える：**倍率は「実際のサイズ／100%」**、両面時は**A4横なら短辺とじ・A4縦なら長辺とじ**、初回は1枚だけ両面テストしてズレを確認。

## デザインを変えたいとき
- 見た目はすべて `template/style.css`（位置・サイズは mm / pt）。配置要素は `template/sheet.html.j2`。
- サイズ変更は `layout:` のプリセット（`bridge-a4-10` / `slides-a4-10` / `poker-a4-9` / `bridge-a4-9`）、
  または `layout_override: {card_w: 58, card_h: 88, cols: 5, rows: 2}`。用紙に入らない設定はビルド時にエラーになる。
- 効果テキストが長いカードが多いゲームは `.art` の高さを縮め、`.text` の `top` を上げる。
