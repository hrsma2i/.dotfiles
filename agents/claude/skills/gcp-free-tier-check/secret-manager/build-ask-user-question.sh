#!/usr/bin/env bash
# 無料枠を超えるときの提案用に、AskUserQuestion の入力 JSON を生成する。読み取り専用。
# ひな形は同じディレクトリの ask-user-question.json。現在の数は count-active-versions.sh の出力から取る。
#
# usage: build-ask-user-question.sh BILLING_ACCOUNT_ID --limit N [--add N] [--source URL]
#   --limit N    無料枠の上限（その都度公式ドキュメントで調べた値）。
#   --add N      これから追加する課金対象バージョン数。
#   --source URL 上限値の出典（省略すると「未確認」）。
set -eo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
billing_account="${1:?usage: $0 BILLING_ACCOUNT_ID --limit N [--add N] [--source URL]}"
shift
add=0
limit=""
source_note="未確認"
while [ $# -gt 0 ]; do
  case "$1" in
    --add) add="$2"; shift 2 ;;
    --limit) limit="$2"; shift 2 ;;
    --source) source_note="$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
if [ -z "$limit" ]; then
  echo "--limit is required" >&2
  exit 2
fi

counted=$("$script_dir/count-active-versions.sh" "$billing_account")
total=$(printf '%s\n' "$counted" | sed -n 's/^current_total=//p')

# 破棄候補: 課金対象が 2 個以上のシークレットだけ調べ、最新の enabled（なければ先頭）を残して、残りを候補にする
destroy_weighted=0
destroy_list=""
while IFS=$'\t' read -r project secret active locations; do
  [ "$active" -gt 1 ] 2>/dev/null || continue
  act_v=()
  act_s=()
  while IFS=$'\t' read -r version state; do
    if [ -n "$version" ] && [ "$state" != destroyed ]; then
      act_v+=("$version")
      act_s+=("$state")
    fi
  done < <(gcloud secrets versions list "$secret" --project="$project" --format='value(name.basename(),state)')
  keep=0
  for i in "${!act_v[@]}"; do
    if [ "${act_s[$i]}" = enabled ]; then keep=$i; break; fi
  done
  for i in "${!act_v[@]}"; do
    [ "$i" -eq "$keep" ] && continue
    destroy_list+="${destroy_list:+, }${project}/${secret} v${act_v[$i]}"
    destroy_weighted=$(( destroy_weighted + locations ))
  done
done < <(printf '%s\n' "$counted" | awk -F'\t' 'NF == 4')

after=$(( total + add ))
after_destroy=$(( after - destroy_weighted ))

export BILLING_ACCOUNT="$billing_account" CURRENT="$total" AFTER="$after" LIMIT="$limit" SOURCE="$source_note"
export DESTROY_LIST="${destroy_list:-（破棄候補なし）}" AFTER_DESTROY="$after_destroy"
if [ "$after_destroy" -le "$limit" ]; then export FIT="収まる"; else export FIT="収まらない"; fi

python3 -I - "$script_dir/ask-user-question.json" <<'PY'
import json, os, sys

text = open(sys.argv[1], encoding="utf-8").read()
for key in ["BILLING_ACCOUNT", "CURRENT", "AFTER", "LIMIT", "SOURCE", "DESTROY_LIST", "AFTER_DESTROY", "FIT"]:
    text = text.replace("{{" + key + "}}", os.environ[key])
print(json.dumps(json.loads(text), ensure_ascii=False, indent=2))
PY
