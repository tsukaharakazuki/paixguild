# paixguild

ボードゲーム制作（主にトリックテイキングゲーム）や、そのほかの制作物に使う Claude Skill とツールをまとめたリポジトリです。
Skill ごとにフォルダを分けています。各フォルダの README を参照してください。

## Skill 一覧

| フォルダ | 内容 |
|---|---|
| [tt-playtest-cards](tt-playtest-cards/) | テストプレイ用カードを、カードリスト（CSV）から家庭用プリンター向け PDF（カットライン・裏面付き）に出力する |
| [macha-calendar-creator](macha-calendar-creator/) | 年月を指定して、ミニマルな月間カレンダーを A3 の PDF に出力する（写真入りも可） |

## Skill の使い方

各フォルダには `SKILL.md`（Claude 向けの手順）と、Skill が使うスクリプト・テンプレートが入っています。
フォルダごと Claude の Skill として登録するか、README の手順に沿って手で実行してください。
