# 文献

- **S1** OpenSSF. *Scorecard: Check Documentation*. https://github.com/ossf/scorecard/blob/main/docs/checks.md — 自動実行、版の固定、脆弱性、ライセンスの項目の元。重さは、個人のアプリに合わせてこのスキルで付け直した（仮定）。
- **S2** OWASP. *Top 10:2025*. https://owasp.org/Top10/2025/ — A02 設定の誤り、A03 部品の供給、A04 暗号、A05 注入、A10 例外の扱い。
- **S3** Perry, N., Srivastava, M., Kumar, D., & Boneh, D. (2023). Do Users Write More Insecure Code with AI Assistants? *CCS '23*. https://doi.org/10.1145/3576915.3623157 — AI を使った参加者は、安全でないコードを書きやすく、安全だと思い込みやすかった。当時のモデルでの結果（要旨で確認）。
- **S4** Avelino, G., Passos, L., Hora, A., & Valente, M. T. (2016). A Novel Approach for Estimating Truck Factors. *ICPC 2016*. arXiv:1604.06766 — よく使われる133のシステムの65%で、2人以下が抜けると続けにくくなると推定（要旨で確認）。
- **S5** Osmani, A. (2026). *Critical thinking when agents do the work*. — 先に予想する、証拠を先に見る、AI が決めたことを書き出させる。実務者の意見で、研究ではない。
- **S6** 実行環境のサポート期限：Node.js https://endoflife.date/nodejs 、Python https://devguide.python.org/versions/ 。2027-01-01 に確認し `data/eol.json` に写した。変わるので、半年ごとに見直す。
- **S7** W3C. *WCAG 2.2*. https://www.w3.org/TR/WCAG22/ — 1.1.1 代わりの文、1.4.4 文字の拡大、2.4.7 焦点の表示、3.1.1 ページの言語、2.3.3 動き。調べるのは書き方だけで、適合の判定ではない。
- **S8** Nielsen, J., & Landauer, T. K. (1993). A mathematical model of the finding of usability problems. *INTERCHI '93*. — 少人数の試用でも多くの問題が見つかるという考えの元。「3人」はこのスキルの仮定。*原文は未確認。*
- **S9** OWASP. *API Security Top 10 2023*. https://owasp.org/projects/api-security-project — API1 持ち主の確認の抜け、API4 使われすぎ、API10 外部の API の使い方。
- **S10** Wiggins, A. *The Twelve-Factor App*. https://12factor.net/ — III 設定、X 開発と本番の一致。*今回は読み直していない。*
- **S11** GitHub. *Secure use reference*. https://docs.github.com/en/actions/reference/security/secure-use — 権限は必要な分だけ、部品はコミット番号で固定。GitHub 公式の部品（actions/）は、このスキルでは版の名前でもよいとした（仮定）。
- **S12** OWASP. *Top 10 for LLM Applications*. https://genai.owasp.org/ — 外から来た文による指示の乗っ取りなど。*今回は読み直していない。*
- **S13** Apple. *2025 App Store Transparency Report*. https://www.apple.com/legal/app-store/transparency/2025/ — 9,100,620件の提出のうち 2,093,244件を差し戻し。最も多い区分は Performance。権限と個人情報の細かい決まりは App Review Guidelines を見る（*今回は全文を読み直していない*）。
- **S14** Google. *App testing requirements for new personal developer accounts*. https://support.google.com/googleplay/android-developer/answer/14151465 — 2023年11月13日より後に作った個人アカウントは、12人以上・14日続けての公開前テストが要る。2027-01-01 に確認。変わることがある（以前は20人）。
- **S15** Microsoft. *Code signing options*. https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options 、Electron. *Code Signing*. https://www.electronjs.org/docs/latest/tutorial/code-signing — 署名がないと警告が出る。勧められている署名サービスは、個人では米国とカナダだけが対象。2027-01-01 に確認。
- **S16** Anthropic. *frontend-design* スキル（2026年9月の版）— AI が作る見た目の偏りとして、生成りの背景・セリフ体・素焼き色（#D97757 付近）、黒地に蛍光色、同じ角丸カードの並び、字間を広げた小さな見出し、番号、矢印などを挙げている。ボタンの言葉と用語をそろえる考え方も同じ所から。グラデーション型は、デザイナーや開発者の記事に共通して出てくる特徴（研究ではない）。流行は変わるので、半年ごとに見直す。「4つ以上、または生成り＋もう1つ」という基準は仮定。
- Matthews, T., Judge, T. K., & Whittaker, S. (2012). *CHI 2012*. — 人物像は実際の利用者データの代わりにならない。姉妹スキルでの整理を引き継いだ。
- Pruitt, J., & Grudin, J. (2003). *DUX 2003*. — 人物像の重みで優先順位をつける方法。

人物像52種類（場面・納得する証拠・見落としがちなことを含む）、重さ、重み、基準値（600行、30%など）は、このスキルが置いた仮定。
