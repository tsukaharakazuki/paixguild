# macha-calendar-creator — A3 月間カレンダー PDF ジェネレーター

年月を指定すると、文字だけのミニマルな月間カレンダー「macha calendar」を
**A3 の PDF** に出力する Claude Skill です。

![サンプル](docs/preview.png)

| 項目 | 内容 |
|---|---|
| 用紙 | A3横（写真を上に置くレイアウトのみ A3縦） |
| デザイン | 白地に黒、Helvetica 系の Bold、月曜始まり |
| 写真 | 月ごとに任意。全面背景、または上半分に配置 |
| 印刷 | 文字はアウトライン化済み。入稿用の塗り足しにも対応 |

サンプル出力：[docs/sample_2027-01.pdf](docs/sample_2027-01.pdf)

## Claude で使う

このフォルダを Claude の Skill として登録すると、
「2027年4月のカレンダー作って」「2027年の1年分」のように頼むだけで PDF が返ってきます。
写真を入れたい月は、写真を添えて「この写真を背景に4月」と頼みます。
手順は [SKILL.md](SKILL.md) に書かれています。

## 手で使う

```bash
pip install reportlab fonttools pillow numpy   # HEIC の写真を使うなら pillow-heif も

python3 scripts/make_calendar.py 2027-01             # 1か月
python3 scripts/make_calendar.py 2027-01:2027-12     # 12か月を1つの PDF に
python3 scripts/make_calendar.py 2027-04 --photo photo.jpg                     # 全面背景
python3 scripts/make_calendar.py 2027-04 --photo photo.jpg --layout photo-top  # A3縦、上に写真
```

オプション
- `-o` … 出力ファイル名
- `--focus 0.5,0.3` … 写真の切り抜きで残す中心（左上が 0,0）
- `--text black|white` … 写真に載せる文字の色（既定は写真の明るさから自動）
- `--veil 0.3` … 写真に膜を重ねて文字を読みやすくする（0〜1）
- `--bleed 3` … 塗り足し（mm）。印刷所への入稿用
- `--gap 0.02` … 2桁の数字のすき間（em）
- `--font` … 使う Helvetica Bold のフォントファイル

## ファイル構成

```
macha-calendar-creator/
├── SKILL.md                      Claude 用の手順
├── scripts/
│   └── make_calendar.py          PDF ジェネレーター
├── assets/
│   ├── original-design.png       元デザイン（太字・詰め組みにする前）
│   └── fonts/
│       ├── texgyreheros-bold.otf 同梱フォント
│       └── GUST-FONT-LICENSE.txt フォントのライセンス
└── docs/                         サンプル出力
```

## フォント

Helvetica は再配布できないため、同系の字形のフリーフォント TeX Gyre Heros Bold を同梱しています。
macOS では標準の Helvetica を自動で使います。手持ちの Helvetica Bold で組む場合は `--font` で指定してください。
Helvetica のフォントファイルは、このリポジトリにコミットしないでください。
