# Secret Manager

シークレットの作成・バージョン追加の前に、課金アカウント全体の有効バージョン数を確認する。

## 無料枠の考え方

- 課金対象になるのは「有効（enabled）または無効（disabled）」のバージョン。破棄（destroyed）済みだけが課金されない。無効にしても費用は減らない。
- 無料枠の上限値は、公式の料金ページで都度調べる（[Secret Manager pricing](https://cloud.google.com/secret-manager/pricing)）。この文書には書かない。
- 無料枠は課金アカウント全体で集計される。別のプロジェクトのシークレットを足しても超過する。
- バージョンは、レプリケーション先のロケーション数ごとに数える。自動レプリケーションは実測で 1 ロケーション分だった（2026-11 の請求書の使用量と有効バージョン数が合った）。
- アクセス回数・ローテーション通知にも無料枠がある。このスクリプトは数えない。

## 確認

```bash
# 現在の数
./count-active-versions.sh <BILLING_ACCOUNT_ID>
# 1 個追加した後の判定（--limit には調べた上限値を渡す）
./count-active-versions.sh <BILLING_ACCOUNT_ID> --add 1 --limit <上限>
# 超過するときの提案用の AskUserQuestion の入力 JSON を生成する（--source には上限の出典 URL）
./build-ask-user-question.sh <BILLING_ACCOUNT_ID> --add 1 --limit <上限> --source <URL>
```

- `gcloud billing projects list` で課金アカウントに紐づく全プロジェクトを対象にする。
- Secret Manager API が無効なプロジェクトは、有効化を提案せずに飛ばす。
- 値（シークレットの中身）は取得しない。一覧と状態だけを読む。

## 超過するときの提案

`build-ask-user-question.sh` で生成した AskUserQuestion の入力 JSON をそのまま使って提案する。案の内容は `ask-user-question.json` に書いてあるので、ここには書かない。

- 破棄候補がない（生成結果が「破棄候補なし」）ときは、「旧バージョンを破棄する」を選択肢から外し、(Recommended) を別の案に移す。
- 「旧バージョンを破棄する」が選ばれたら、破棄の前に固定参照を確認する。コード側が `versions/latest` を読んでいるかに加えて、Cloud Run などのデプロイ設定の `secretKeyRef` のバージョン指定も見る。破棄は `gcloud secrets versions destroy N --secret=S --project=P`。
- 更新のたびに増えるシークレット（Cookie など）は、恒久対策として、更新処理の中で、新バージョンの追加に成功した後に旧バージョンを破棄するようにする。提案に添える。
