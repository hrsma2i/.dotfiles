"""ローカルのセッション記録（ccusage と同じデータ源）から、トークンの実績を集計する。

分母は公式の上限ではなく、過去の完了済み期間（5 時間ブロック・週・月）の最大値で代用する。
トークン数は入力 + 出力 + キャッシュ作成。キャッシュ読み取りは上限への数え方が未確認なので含めない。
"""

import glob
import json
import os
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta


BLOCK_HOURS = 5
PROJECT_GLOBS = ["~/.claude/projects/**/*.jsonl", "~/.config/claude/projects/**/*.jsonl"]


@dataclass(frozen=True)
class Measurement:
    """集計したトークンの実績。分母は公式の上限ではなく、完了済み期間の最大値。"""

    records_from: str  # 記録の最古の時刻（ISO 8601）
    run_tokens: int | None  # 現状の 1 回分。セッション ID が無ければ None
    max_5h_tokens: int | None  # 過去最大の 5 時間ブロック。完了済みが無ければ None
    max_week_tokens: int | None  # 過去最大の週
    max_month_tokens: int | None  # 過去最大の月


def read_usage_entries():
    # 同じメッセージがストリーミングで複数行に出るので、メッセージ ID とリクエスト ID で重複を除く
    entries = {}
    for pattern in PROJECT_GLOBS:
        for in_session_jsonl in glob.glob(os.path.expanduser(pattern), recursive=True):
            for line in open(in_session_jsonl, encoding="utf-8", errors="ignore"):
                if '"usage"' not in line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                message = record.get("message") or {}
                usage, timestamp = message.get("usage"), record.get("timestamp")
                if not usage or not timestamp:
                    continue
                tokens = sum(usage.get(k, 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens"))
                when = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone()
                entries[(message.get("id"), record.get("requestId"))] = (when, tokens, os.path.basename(in_session_jsonl))
    return sorted(entries.values(), key=lambda entry: entry[0])


def max_of_completed_periods(totals, first, now):
    """開始が最初の記録以降で、終了が現在以前の期間だけから最大を選ぶ。"""
    complete = [tokens for (start, end), tokens in totals.items() if start >= first and end <= now]
    return max(complete) if complete else None


def measure_token_usage(session_id=None):
    entries = read_usage_entries()
    first, now = entries[0][0], datetime.now().astimezone()
    blocks, weeks, months = defaultdict(int), defaultdict(int), defaultdict(int)
    block_end = None
    for when, tokens, _ in entries:
        if block_end is None or when >= block_end:
            block_start = when.replace(minute=0, second=0, microsecond=0)
            block_end = block_start + timedelta(hours=BLOCK_HOURS)
        blocks[(block_start, block_end)] += tokens
        week_start = (when - timedelta(days=when.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        weeks[(week_start, week_start + timedelta(days=7))] += tokens
        month_start = when.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        months[(month_start, next_month)] += tokens
    run_tokens = None
    if session_id:
        run_tokens = sum(tokens for _, tokens, session_jsonl_name in entries if session_jsonl_name == f"{session_id}.jsonl")
    measurement = Measurement(
        records_from=first.isoformat(),
        run_tokens=run_tokens,
        max_5h_tokens=max_of_completed_periods(blocks, first, now),
        max_week_tokens=max_of_completed_periods(weeks, first, now),
        max_month_tokens=max_of_completed_periods(months, first, now),
    )
    return measurement
