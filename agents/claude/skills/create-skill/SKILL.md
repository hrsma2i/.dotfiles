---
name: create-skill
description: >-
  TRIGGER when: skill（SKILL.md）を新規作成・改修する、skill の description やスクリプトを直す、skill を作り直す。
  DO NOT TRIGGER when: CLAUDE.md や rules など skill 以外の知識を保存する（learn を使う）。
allowed-tools: Bash(uv run "${CLAUDE_SKILL_DIR}/scripts/generate_assignment_table.py" *), Bash(uv run "${CLAUDE_SKILL_DIR}/scripts/prepare_skill_content.py" *), Bash(uv run "${CLAUDE_SKILL_DIR}/scripts/generate_skill.py" *)
---

作る skill の名前を決め、処理を洗い出し、担当とトークン消費の見積もりを JSON にして、振り分け表を生成する。

1. skill 名を決める

- 候補を 2〜4 つ考え、AskUserQuestion で提案する（推奨を先頭に置き、末尾に「（推奨）」を付けて、理由を description に書く）
- 回答は、後のスクリプトに渡すので覚えておく
- ユーザーが明示した場合は不要

2. 処理を実行順に洗い出し、担当・見積もり・言語を決めて、JSON にして保存する

- 担当（`handler`）
  - script: 決定的なロジックは極力 script に担当させる。目的は、揺れを減らし、トークンを節約するため。
  - LLM に頼らざるを得ない場合
    - claude_p: 入出力が閉じていて、判断を戻す必要がない処理
    - main_claude: ユーザーとのやりとりや文脈の判断を戻す必要がある処理。
  - user: ユーザーの確認や選択が要る処理。前段に必ず「main_claude による AskUserQuestion の実行」と「script による AskUserQuestion の入力 JSON を生成する」処理が必要。
- 見積もり
  - `tokens_now` はスクリプト化しない場合の消費
  - `tokens_after` は、担当が script の処理だけに書く（スクリプト化後の消費）
- スクリプト（担当が script の処理だけに書く）
  - `command`・`function`・`inputs`・`outputs` を書く
  - 連続する script の処理は、同じ `command`（1 つのスクリプトファイル）にまとめる。責務は `function`（スクリプト内の関数名）で分ける
  - `inputs` / `outputs` は、その処理が読む・書くファイル名（例: `foo.json`）。前の処理の `outputs` が、次の処理の `inputs` になる
- 言語（担当が script の処理だけに書く）
  - `language` に推奨する言語、`language_reason` にその根拠を、処理ごとに書く。同じ `command` の処理は同じ `language` にする
  - 選択肢は次の例（ここに無い言語でもよい）
    - python: 標準ライブラリだけで書けるなら依存なしで動く。JSON・ファイル処理やデータ集計に向く
    - node（TypeScript）: ユーザーが使っているログイン済み Chrome を CDP で操作したい処理。Google Apps Script（clasp）や Next.js など、TypeScript の資産があるとき
    - bash: gcloud などの CLI をつなぐだけの薄い処理。複雑な分岐やデータ処理には向かない
    - go: 並列化や速度が求められる処理。単一バイナリで配布したいとき
    - swift: OCR（Vision）など、Apple のフレームワークが要る処理。iOS・macOS アプリとの連携
    - DuckDB（SQL）: CSV など表データの集計・結合
- 保存先は任意のパスでよい。処理の順序が実行順になる
- 形式:

  ```json
  {
    "processes": [
      {
        "title": "処理名",
        "summary": "概要",
        "handler": "script",
        "command": "scripts/xxx.py",
        "function": "fetch_something",
        "language": "python",
        "language_reason": "標準ライブラリだけで JSON を処理できる",
        "inputs": [],
        "outputs": ["something.json"],
        "tokens_now": 5000,
        "tokens_after": 500
      },
      {
        "title": "処理名",
        "summary": "概要",
        "handler": "main_claude",
        "tokens_now": 3000
      }
    ]
  }
  ```

3. 振り分け表を生成する

- `uv run "${CLAUDE_SKILL_DIR}/scripts/generate_assignment_table.py" --help` で使い方を確認し、保存した JSON と作業用ディレクトリを渡して実行する
