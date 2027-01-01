# persona-appdev

**日本語** · [English](README.en.md) · [Deutsch](README.de.md)

**アプリ開発**のコードと公開後の運用を、関わる人の人物像（ペルソナ）で点検するスキルです。リポジトリを先に測り、「誰が、いつ困るか」に当てて、直す順番を出します。個人の小さなアプリに会社向けの基準を当てないよう、最初にアプリの性格を聞きます。

**姉妹スキル**（このスキルはコードと公開後の運用を見ます。ほかのことは次のスキルで見ます）

- [persona-builder](https://github.com/satosugarforwork44x-lang/persona-builder)：だれのためのアプリかを決める。利用者の人物像を、調べた資料から作ります
- [persona-validation](https://github.com/satosugarforwork44x-lang/persona-validation)：一般の人が使うアプリ、ゲーム、診断を、公開前に試す。大勢の仮の利用者に使わせ、どこで迷い、どこでやめるかを調べます
- [persona-tech](https://github.com/satosugarforwork44x-lang/persona-tech)：技術者が仕事で使うツール（計算、測定、解析など）の、使いにくい所を見つけて順位を付けます
- [persona-biz](https://github.com/satosugarforwork44x-lang/persona-biz)：事業計画、見積もり、投資の話が成り立つかを点検します

## 効果

- **多面的な視点**：開発に関わる 52 種類の人物像（9 グループ）から、アプリに合う人だけを選んで点検する。自分だけで使うツールなら 2 人、公開する個人の Web アプリ（付属の設定例）なら 34 人
- **トークンの削減**：先にスクリプトで測るので、コードを全部は読ませない。Django では、コード全体が約 720 万トークン、測定結果は約 4,700 トークン（約 1/1500）
- **同じ結果**：同じコードなら測定は毎回同じ（有名なオープンソース 6 つで 2 回ずつ確認）。直す前と後を比べられる。欠点を 25 個入れた付属の架空アプリでは 25 個を検出し、直した版では誤検知 0

測り方と数字の詳細：[docs/EFFECTS.md](docs/EFFECTS.md)（2027-01-01 測定）

## できること

| やること | 中身 |
|---|---|
| 性格を聞く | 16問の質問で、対象の判定と座る人を決める |
| 測る | 技術選び、画面の土台、導線、見た目と名前、サーバー側、テスト、公開、保守、権利と安全の9段階。読むだけで、アプリのコードは実行しない |
| わざと壊す | 写しの計算を間違えさせ、テストが気づくかを調べる |
| 順番をつける | 52種類の人物像の重みで、判定 D1〜D65 を並べる |
| 正直に報告する | 短い報告と詳しい報告に分け、未確認、合格が示していないこと、代わりに決めたことを出す |

## 段階ごとの使い方

| 段階 | すること | 出るもの |
|---|---|---|
| 構想（コードはまだ） | 先に決めることを選ぶ。合否は出さない | `PLAN.md` |
| 作りかけ | 今直さないと高くつくものだけ見る | `REVIEW.md`（絞った版） |
| 完成・公開ずみ | 測って、直す順番を出す | `REVIEW.md` と詳細 |

## Claude に入れる

```bash
git clone https://github.com/satosugarforwork44x-lang/persona-appdev
cd persona-appdev
python3 scripts/build_skill.py          # SKILL.md を点検し dist/persona-appdev.skill を作る
```

- **Claude（アプリ）**：`dist/persona-appdev.skill` をスキルとして追加します（組織でアップロードが許可されている場合）。中身は zip です。画面での操作は[公式の説明](https://support.claude.com/en/articles/12512180-use-skills-in-claude)を見てください。
- **Claude Code**：zip を展開し、`persona-appdev/` フォルダを `~/.claude/skills/`（自分用）またはプロジェクトの `.claude/skills/` に置きます。

## 頼み方の例

- 「アプリの構想を整理して。先に決めることは？」
- 「このリポジトリを公開前に点検して。直す順番も出して」
- 「画面と導線と名前だけ見て。AI っぽい見た目も指摘して」

英語やドイツ語など、ほかの言語で頼んでも構いません。Claude は頼まれた言語で答えます。

最初に、だれが使うか、どの段階かなどを聞かれます。わからない質問は「わからない」で構いません。

## スクリプトだけで使う

Python 3.11 以上で動き、追加の部品は要りません。報告は日本語・英語・ドイツ語で出せます。下のコマンドに `--lang en` か `--lang de` を付けてください（何も付けなければ日本語）。

```bash
# 構想（コードはまだ）
python3 scripts/plan.py --template -o idea.json              # 用紙を書き出す
python3 scripts/review.py --questions                        # 質問を見て profile.json を書く
python3 scripts/plan.py profile.json idea.json -o PLAN.md    # 構想を点検する

# 作りかけ・完成
python3 scripts/scan_repo.py ../my-app -o scan.json --audit  # 測る（--audit は部品名を外部へ問い合わせる）
python3 scripts/mutate_check.py ../my-app mutations.json -o mutate.json       # テストがあるとき。テストを実行する
python3 scripts/review.py profile.json scan.json --mutate mutate.json -o REVIEW.md   # なければ --mutate を省く
python3 scripts/review.py profile.json scan.json --only design -o DESIGN.md   # 画面・導線・見た目・名前だけ

bash examples/selftest.sh                                    # このスキルの自己テスト
```

## 構成

| パス | 内容 |
|---|---|
| `docs/EFFECTS.md` | 効果の測り方と結果 |
| `SKILL.md` | 手順と守ること |
| `data/issues.json`、`data/roster.json`、`data/profile.json` | 判定、人物像、質問の元データ |
| `docs/decisions.md` | このスキルの作り方を決めた理由 |
| `data/eol.json` | 実行環境のサポート期限（確認日つき） |
| `references/app_profile.md` | 最初に聞く質問 |
| `references/issues.md` | 判定、直し方、困る人 |
| `references/roster.md` | 人物像 |
| `references/verification.md` | 点検そのものの確かめ方 |
| `references/design_review.md` | 画面・導線・名前の見方、見慣れた型（AI・Claude っぽさ）の数え方と伝え方 |
| `references/report.md` | 報告の型 |
| `references/pitfalls.md` | つまずきやすい点 |
| `references/bibliography.md` | 文献と仮定 |
| `scripts/scan_repo.py` | 測る |
| `scripts/mutate_check.py` | わざと壊す |
| `scripts/plan.py`、`data/concept.json`、`references/concept.md` | 構想の点検と、その問い |
| `scripts/review.py` | 順番をつけて報告する |
| `scripts/lang.py`、`data/lang/` | 報告を英語とドイツ語で出すしくみと、その訳 |
| `scripts/gen_docs.py`、`scripts/check_docs.py` | 文書を作り直す、食い違いを調べる |
| `scripts/build_skill.py` | `.skill` ファイルを作る |
| `examples/solo_developers.personas.json` | このスキルを使う個人開発者の人物像（persona-builder の形式、仮定が中心） |
| `examples/selftest.sh`、`examples/check_lang.py` | 架空のアプリでの自己テスト、訳の抜けの検査 |

## 限界

- 人物像は、実際の利用者や専門家の代わりにはなりません。
- 自動の検査は決まった書き方だけを探します。安全や法律の最終判断には、専門の道具と専門家が要ります。
- 重さ・重み・基準値は仮定です。鍵は今のファイルだけを調べ、履歴は調べません。

MIT License
