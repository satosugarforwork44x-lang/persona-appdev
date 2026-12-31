---
name: persona-appdev
description: アプリ開発のコードと公開後の運用を、関わる人の人物像（半年後の自分、引き継ぐ人、テスト担当、安全の担当、運用担当、権利を見る人、AIに任せきりの開発者、更新でデータが消えた利用者など）で点検するスキル。リポジトリを測り、テストの抜け、甘いテスト、部品の脆弱性、鍵の混入、動かない手順書、戻す手順、古くなるデータ、素材の権利、説明できない変更を事実で見つけ、直す順番をつける。個人の小さなアプリには規模に合う基準だけを当てる。Webアプリやツールの公開前の点検、AIに書かせたコードの確認、何から直すか、保守や引き継ぎの準備を頼まれたときに使う。画面の使いやすさは persona-validation / persona-tech、事業性は persona-biz。Review an app's repository, tests, release and upkeep with weighted developer personas and measured facts.
---

# アプリ開発を、関わる人の人物像で点検する

リポジトリを先に測り、その事実を「誰が、いつ困るか」に当てて、直す順番を出す。人物像は点検の道具で、実在の人の描写ではない。

**利用者の言語で返す**（スクリプトの報告は日本語）。やさしい言葉で書き、判定の番号（D1 など）には必ず意味を添える。数字には出どころを付け、なければ**仮定**と書く。

## ほかのスキルとの分担

| スキル | 見るもの |
|---|---|
| persona-builder | 誰のための製品か |
| persona-validation | 一般向けの画面の使いやすさ |
| persona-tech | 技術ツールの使いやすさ |
| persona-biz | 事業として成り立つか |
| persona-job | 就職・転職の応募 |
| **persona-appdev**（これ） | コード、テスト、公開、保守 |

## 手順

作業一覧を作って進める。

0. **アプリの性格を聞く**（`references/app_profile.md`、`python3 scripts/review.py --questions`、12問の質問）。リポジトリを読んでわかることは聞かずに埋め、推測した項目は後で確かめる。わからない項目は書かずに残す。`profile.json` に書く。
1. **測る前に予想を書く**。持ち主に「まずそうな所」を3つ聞き、自分の予想も理由つきで `notes.json` に書く。結果を見た後には足さない。もらえなければ、そう記録する。
2. **測る**：`python3 scripts/scan_repo.py <リポジトリ> -o scan.json --audit`。読むだけで、コードは実行しない。中心部分のファイルを名前から見つけられないときは `--logic` で指定する。`--audit` は部品名と版を外部へ問い合わせるので、社外秘のリポジトリでは先に断る。
3. **見つかったものを、1件ずつコードで確かめる**。自動の検査は書き方を探すだけで、誤りも出す。誤りなら `facts.json` に `"hit": false` と理由を書く。「手で確認」の判定（D12、D14、D18、D19、D21）も、見て根拠を書く。見ていないものは書かない。
4. **わざと壊す**（テストがあるとき）：中心部分から3つほど、値・境目・条件を選び、`mutations.json` に書いて `python3 scripts/mutate_check.py <リポジトリ> mutations.json -o mutate.json`。写しだけを壊すが、テストのコマンドは実行されるので、信頼できるリポジトリだけで使う。
5. **順番をつける**：`python3 scripts/review.py profile.json scan.json --facts facts.json --mutate mutate.json --notes notes.json -o REVIEW.md`。判定 D1〜D22 を、座った人物像の重みと問題の重さで並べる。
6. **結果を疑う**（`references/verification.md`）：上位3件について「何が本当なら、これは誤りか」を考えて見に行く。合格も含めて3件以上を手で確かめ直す。代わりに決めたことを全部書く。
7. **報告する**（`references/report.md`）：先に直す3つ、決めてほしいこと、未確認、の順。全部の表は後ろに置く。
8. **直すときは持ち主の了解をとる**。1回に1つ直し、テストを先に書き、もう一度測って比べる。

## 守ること

- **事実のない指摘をしない**。人物像の感想だけで問題を挙げない。
- **規模に合わせる**。1人で作る試作品に、会社向けの基準を当てない。対象外の判定は責めない。
- **「問題なし」と書かない**。調べた範囲、調べていない範囲を書く。
- **鍵の値を書かない**。場所と種類だけを伝え、まず無効にするよう勧める。
- **穴の突き方を書かない**。直すのに要る説明だけにする。持ち主のものでないリポジトリや動いているサービスを攻撃して試さない。
- 作った人を評価しない。見るのはコードと仕組みで、書いたのが人か AI かで基準を変えない。
- 実在の人をもとに人物像を作らない。非公開のコードや社内の名前を、例や外部の道具に出さない。
- 何を出すか、いつ公開するかは持ち主が決める。

## ファイル

- `scripts/scan_repo.py` — リポジトリを測る（標準ライブラリだけ。git と npm / pip-audit は、あれば使う）
- `scripts/mutate_check.py` — 写しをわざと壊し、テストが気づくかを調べる
- `scripts/review.py` — 人物像を座らせ、順番をつけて報告する
- `scripts/gen_docs.py` — `data/` から文書を作り直す（`--check` は確認だけ）
- `scripts/check_docs.py` — README と実物の食い違いを調べる
- `scripts/build_skill.py` — `dist/persona-appdev.skill` を作る（`--check` は確認だけ）
- `data/issues.json`・`data/roster.json`・`data/profile.json` — 判定、26種類の人物像、質問の元データ
- `references/` — `app_profile.md`、`issues.md`、`roster.md`、`verification.md`、`report.md`、`pitfalls.md`、`bibliography.md`
- `examples/selftest.sh` — 架空のアプリで全体を確かめる
