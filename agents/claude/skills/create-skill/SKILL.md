---
name: create-skill
description: >-
  TRIGGER when: skill（SKILL.md）を新規作成・改修する。
  DO NOT TRIGGER when: CLAUDE.md や rules など skill 以外の知識を保存する（learn を使う）。
---

## 手順

1. `anthropic-skills:skill-creator` を呼び、skill 作成の一般的な進め方（設計・テスト・description 最適化）は標準に従う
   - 以下と重複する内容は標準に譲り、ここには書かない
   - 標準と矛盾する場合は、以下の規約を優先する
2. SKILL.md を編集する前に https://code.claude.com/docs/ja/skills を取得して仕様を確認し、frontmatter パラメータと文字列置換を可能な限り活用する
3. description を以下に沿って書く
   - TRIGGER when / DO NOT TRIGGER when で具体的なトリガー条件を明示する
   - 標準の方針どおり pushy に書く（関連しそうな場面を広めに挙げ、明示的に頼まれなくても呼ばれるようにする）
   - 複数条件がある場合は論理関係（and / or）を明記する
   - 250文字以内に収める（超過分は切り捨てられる）
4. 本文を以下に沿って書く
   - 手順は本質的かつ簡潔に書く。見出しの行は短くする
   - 詳細な手順やルールは、独立した節にせず、対応するステップの子として箇条書きにする
5. 編集後は `mcp__ide__getDiagnostics` で frontmatter にエラーがないか確認する
   - frontmatter は valid な YAML として書く。`[...]` を含む文字列はクォートしないと配列と解釈される
     - NG: `argument-hint: [issue-number]`
     - OK: `argument-hint: "[issue-number]"`
