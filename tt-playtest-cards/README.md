# tt-playtest-cards — テストプレイ用カード PDF ジェネレーター

トリックテイキングなどのカードゲームのテストプレイ用カードを、
**カードリスト（CSV）から家庭用プリンター向けの PDF** に出力する Claude Skill とデザインテンプレートです。

![サンプル](docs/preview.png)

| 項目 | 内容 |
|---|---|
| 標準サイズ | 56×87mm（ブリッジサイズ・スリーブ対応）、A4横に5列×2段＝10枚 |
| そのほかのプリセット | 57×85mm（A4横10枚）／ 63×88mm ポーカー（A4縦9枚）／ 56×87mm（A4縦9枚） |
| カードの要素 | 左右上の数字＋スート記号、カード名、アイコン/イラスト枠、得点バッジ、効果テキスト、版・ID |
| 印刷補助 | 紙端まで伸びたカットライン、裏面ページ（両面印刷で表の真裏に来るよう並びを反転） |

サンプル出力：[docs/sample_v0.1.pdf](docs/sample_v0.1.pdf)

## Claude で使う

このフォルダを Claude の Skill として登録すると、
「Clacksman の v0.3 を刷って（カードリストを貼る／CSVを添付）」のように頼むだけで PDF が返ってきます。
手順は [SKILL.md](SKILL.md) に書かれています。

## 手で使う

```bash
pip install jinja2 pyyaml          # PDF 化には Chrome / Chromium が必要（playwright があれば使用）

cp -r sample my_game               # 作業フォルダを作る
# my_game/deck.yaml と my_game/cards.csv を編集
python3 build.py my_game/deck.yaml # → my_game/<output>.pdf
```

オプション
- `--only R01,B05` … 指定した ID のカードだけ出力（刷り直し用）
- `--html` … 確認用の HTML も出力

## ファイル構成

```
tt-playtest-cards/
├── SKILL.md              Claude 用の手順
├── build.py              PDF ジェネレーター
├── template/
│   ├── sheet.html.j2     カードの配置（どの要素をどこに出すか）
│   └── style.css         デザイン（位置・大きさ・色。単位は mm / pt）
├── fonts/
│   ├── Anton-Regular.ttf 数字用フォント
│   └── OFL.txt           フォントのライセンス（SIL Open Font License 1.1）
├── sample/
│   ├── deck.yaml         デッキ設定のサンプル
│   └── cards.csv         カードリストのサンプル
└── docs/                 サンプル出力
```

## カードリスト（cards.csv）

| 列 | 内容 |
|---|---|
| `id` | カード固有ID（例 R01）。カード下部に表示。`#` で始まる行は無視 |
| `suit` | deck.yaml の `suits` のキー |
| `rank` | 角に出る数字／文字 |
| `name` | カード名（任意） |
| `points` | 得点（任意、バッジ表示） |
| `text` | 効果テキスト（任意） |
| `icon` | 画像パス（png/jpg/svg）→画像、文字→グレー枠に文字、空→大きなスート記号 |
| `count` | 同じカードの枚数（既定 1） |

## デッキ設定（deck.yaml）

`title`（ゲーム名）、`version`（版）、`output`（PDF名）、`layout`（サイズのプリセット）、
`suits`（スートごとの記号と色）、`back`（裏面）などを設定します。詳しくは [sample/deck.yaml](sample/deck.yaml) のコメントを参照してください。

## 印刷のコツ

- 倍率は必ず **「実際のサイズ」／100%**
- 両面印刷は **A4横なら短辺とじ、A4縦なら長辺とじ**。最初は1枚だけ両面で刷ってズレを確認
- スートは色だけでなく記号も変えておくと、モノクロ印刷でも区別できます
