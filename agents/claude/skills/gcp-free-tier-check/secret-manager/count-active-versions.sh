#!/usr/bin/env bash
# 課金アカウントに紐づく全プロジェクトの Secret Manager の課金対象バージョン数（enabled + disabled）を数える。読み取り専用。
#
# usage: count-active-versions.sh BILLING_ACCOUNT_ID [--add N] [--limit N]
#   --add N    これから追加する課金対象バージョン数。追加後の合計も出す。
#   --limit N  無料枠の上限（その都度公式ドキュメントで調べた値）。渡すと判定も出す。
set -eo pipefail

billing_account="${1:?usage: $0 BILLING_ACCOUNT_ID [--add N] [--limit N]}"
shift
add=0
limit=""
while [ $# -gt 0 ]; do
  case "$1" in
    --add) add="$2"; shift 2 ;;
    --limit) limit="$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

total=0
printf '%s\t%s\t%s\t%s\n' PROJECT SECRET ACTIVE_VERSIONS LOCATIONS
for project in $(gcloud billing projects list --billing-account="$billing_account" --format='value(projectId)'); do
  # API が無効なプロジェクトで gcloud が有効化を提案しないよう、先に有効かどうかを確認する
  enabled=$(gcloud services list --enabled --project="$project" \
    --filter='config.name=secretmanager.googleapis.com' --format='value(config.name)')
  if [ -z "$enabled" ]; then
    printf '%s\t(Secret Manager API disabled)\t0\t-\n' "$project"
    continue
  fi
  # 自動レプリケーションは 1 ロケーション、ユーザー管理は指定したレプリカ数として数える
  while IFS=$'\t' read -r secret replicas; do
    [ -z "$secret" ] && continue
    locations=$(( replicas > 0 ? replicas : 1 ))
    active=$(gcloud secrets versions list "$secret" --project="$project" --format='value(state)' | grep -c -v '^destroyed$' || true)
    printf '%s\t%s\t%s\t%s\n' "$project" "$secret" "$active" "$locations"
    total=$(( total + active * locations ))
  done < <(gcloud secrets list --project="$project" --format='value(name.basename(),replication.userManaged.replicas.len())')
done

echo
echo "current_total=$total"
if [ "$add" -gt 0 ]; then
  echo "after_add_total=$(( total + add ))"
fi
if [ -n "$limit" ]; then
  after=$(( total + add ))
  if [ "$after" -le "$limit" ]; then
    echo "result=OK (${after} <= ${limit})"
  else
    echo "result=OVER (${after} > ${limit})"
  fi
fi
