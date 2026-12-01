---
name: create-skill
description: >-
  TRIGGER when: skill（SKILL.md）を新規作成・改修する。
  DO NOT TRIGGER when: CLAUDE.md や rules など skill 以外の知識を保存する（learn を使う）。
---

## 手順

1. 処理はスクリプト主体にし、SKILL.md はそれを呼ぶラッパーにする。ただし、スクリプト化のメリットが薄ければスクリプト化しない
   - 目的は、処理を決定論的にして揺れを減らし、トークン・コンテキストを節約すること。スクリプトの使い方（引数・出力の読み方・再開の方法）は SKILL.md に書かず、スクリプト側に書く。SKILL.md には、どのスクリプトをいつ呼ぶかだけを書く
   - 使い方はスクリプトの冒頭コメントと `--help` に書き、出力 JSON にも次にやることを `message` で含める。SKILL.md からは `--help` を読むよう指示する
   - メリットが薄い例: 手順が数行で済む、処理のほとんどが判断や文章生成で決定論的に書けない、一度きりで使い回さない、スクリプトの保守のほうが重い。この場合は SKILL.md に手順を書く
   - 作る前に、処理ごとに、スクリプト・LLM（`claude -p` / メインの claude）・SKILL.md・ユーザー のどれに任せるかの案を、番号付きの表で提示し、AskUserQuestion で確認する
     - 表には、案ごとの 1 回あたりのトークン・コンテキスト消費量の見積もりと、想定頻度での期間あたりの消費量（利用上限に占める割合）を載せる
     - 想定頻度で上限枠を超過・逼迫しないかを判定し、「安全 / 逼迫 / 超過」のどれかと理由を表に添える。逼迫・超過のときは警告し、消費を減らす案（スクリプト化の範囲を広げる、キャッシュ、頻度を下げるなど）を併せて提示する
     - 見積もりの根拠（入力の大きさ、実行回数、想定頻度、上限枠の値など）と、実測していない数値は「未確認」を併記する。上限枠は記憶で答えず、最新の公式情報かユーザーの契約で確認する
   - ユーザーへの質問・確認・入力が必要なステップでは、チャットに書かず必ず AskUserQuestion を使う（`~/.claude/CLAUDE.md` の Conversation 4 を厳守。推奨案は選択肢の先頭に置く）
     - AskUserQuestion に渡す JSON は、スクリプトが生成したものを手を入れずにそのまま使う。Claude が質問文や選択肢を書き起こさない
     - JSON のスキーマ（questions・options の件数、header の文字数上限など）は、スクリプトを書く前に、Claude Code に同梱の型定義 `$(npm root -g)/@anthropic-ai/claude-code/sdk-tools.d.ts` の `AskUserQuestionInput` で確認する。値を SKILL.md やスクリプトのコメントに写さず、記憶で書かない
       - 型定義が見つからないときは、公式の https://code.claude.com/docs/en/agent-sdk/user-input（表と JSON 例のみで、`required` の指定はない）で確認する
   - スクリプトの言語は bash / python / node（ts）/ go / swift などから適切なものを提案し、AskUserQuestion で確認する。推奨案を先頭にする
   - どうしても必要な箇所（要約・分類・曖昧な判断など）のみ LLM に頼る。頼り方は次のどちらかから選ぶ
     - `claude -p` でサブプロセスを起動する: 入出力が閉じていて、メインの会話に判断を戻す必要がないとき
     - スクリプトを中断可能にする: 質問や判断が必要な箇所で状態を保存して終了し、メインの claude が処理（AskUserQuestion など）してから `--answer` などで再開する
       - 例（node）: [diggram の add-brand](https://github.com/hrsma2i/diggram/blob/main/.claude/skills/add-brand/SKILL.md)（スクリプトは [addBrand.ts](https://github.com/hrsma2i/diggram/blob/main/indexer/src/addBrand.ts)）
       - 例（python）: [fashion-db の add-reference-py](https://github.com/hrsma2i/fashion-db/tree/main/.claude/skills/add-reference-py)（`SKILL.md`、`add_reference.py`、状態は `state.py`）
   - 状態は人間が読める形式（JSON など）のファイルに残し、スクリプトが読み込んで再開できるようにする。現在の step が分かる名前を付ける
   - スクリプトも人間に読みやすく書く。コメントは設計理由だけにする
2. `anthropic-skills:skill-creator` を呼び、skill 作成の一般的な進め方（設計・テスト・description 最適化）は標準に従う
   - 以下と重複する内容は標準に譲り、ここには書かない
   - 標準と矛盾する場合は、以下の規約を優先する
3. SKILL.md を編集する前に https://code.claude.com/docs/ja/skills を取得して仕様を確認し、frontmatter パラメータと文字列置換を可能な限り活用する
4. description を以下に沿って書く
   - TRIGGER when / DO NOT TRIGGER when で具体的なトリガー条件を明示する
   - 標準の方針どおり pushy に書く（関連しそうな場面を広めに挙げ、明示的に頼まれなくても呼ばれるようにする）
   - 複数条件がある場合は論理関係（and / or）を明記する
   - 250文字以内に収める（超過分は切り捨てられる）
5. 本文を以下に沿って書く
   - 手順は本質的かつ簡潔に書く。見出しの行は短くする
   - 詳細な手順やルールは、独立した節にせず、対応するステップの子として箇条書きにする
6. 編集後は `mcp__ide__getDiagnostics` で frontmatter にエラーがないか確認する
   - frontmatter は valid な YAML として書く。`[...]` を含む文字列はクォートしないと配列と解釈される
     - NG: `argument-hint: [issue-number]`
     - OK: `argument-hint: "[issue-number]"`
