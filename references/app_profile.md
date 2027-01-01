<!-- data/ から scripts/gen_docs.py が作る。直接書き換えない -->

# 最初に聞く質問（16問）

答えで、座る人物像と対象の判定が決まる。個人の小さなアプリに会社向けの基準を当てないための段階なので、飛ばさない。わからない項目は書かずに残す。報告に「答えると何人加わるか」が出る。platform は配列で複数書ける。

| 項目 | 質問 | 答え |
|---|---|---|
| `stage` | 今どの段階ですか | 構想だけ（コードはまだ） `"idea"` / 作りかけ（まだ人に渡していない） `"building"` / 完成・公開ずみ `"done"` |
| `scale` | 作る人は何人ですか | 1人 `"solo"` / 数人 `"small_team"` / 会社・組織 `"org"` |
| `exposure` | 誰が使えますか | 自分だけ `"private"` / 社内・仲間 `"internal"` / 誰でも `"public"` |
| `lifetime` | 使い続けますか | 試作・使い捨て `"throwaway"` / 直しながら使い続ける `"maintained"` |
| `platform` | どこで動きますか | ブラウザ `"web"` / PCアプリ `"desktop"` / スマホアプリ `"mobile"` / サーバー `"server"` / コマンド `"cli"` |
| `os` | どの OS に出しますか（スマホ・PC アプリのとき） | iPhone・iPad `"ios"` / Android `"android"` / Windows `"windows"` / Mac `"macos"` / Linux `"linux"` |
| `stores_data` | 利用者のデータを保存しますか | しない `"none"` / 利用者の端末の中 `"device"` / サーバー `"server"` |
| `personal_data` | 個人情報を扱いますか | はい `true` / いいえ `false` |
| `decision` | 結果がお金・安全・仕事の判断に使われますか | はい `true` / いいえ `false` |
| `dated_data` | 料金表や規格値など、古くなるデータを持ちますか | はい `true` / いいえ `false` |
| `external_assets` | 他人や AI が作った絵・3D・音・文字・データを使いますか | はい `true` / いいえ `false` |
| `ai_written` | コードのどれくらいを AI が書きましたか | なし `"none"` / 一部 `"some"` / ほとんど `"most"` |
| `oss` | コードを公開し、他人に使ってもらいますか | はい `true` / いいえ `false` |
| `portfolio` | 作品として人に見せますか | はい `true` / いいえ `false` |
| `accounts` | 利用者はログインしますか | はい `true` / いいえ `false` |
| `ai_feature` | アプリの中で AI を呼びますか | はい `true` / いいえ `false` |
