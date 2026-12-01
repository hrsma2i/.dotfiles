"""処理の一覧（JSON）の読み込みと検証、振り分け表のデータ作り。

処理の洗い出しと担当・見積もりの判断はメイン claude が行う。ここは検証と集計だけを行う。
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from helpers.handlers import Handler
from helpers.measure_token_usage import Measurement
from helpers.templates.plan_md import UNCONFIRMED, PlanReport, StepRow, TotalRow, UsageRow, format_percent, format_thousand_tokens

# 消費割合の判定しきい値。上限そのものは非公開なので、各分母は過去の実績の最大値で代用する
SAFE_BELOW_PCT = 50
TIGHT_BELOW_PCT = 100
VERDICT_ORDER = ["未確認", "安全", "逼迫", "超過"]


@dataclass(frozen=True, kw_only=True)
class Process:
    """作る skill の 1 つの処理。担当と、トークン消費の見積もり。"""

    title: str
    summary: str
    handler: Handler
    command: Optional[str] = None  # 担当がスクリプトのときの呼び出し名（例: scripts/xxx.py）。連続するスクリプトの処理は、同じ command にまとめる
    function: Optional[str] = None  # 担当がスクリプトのときの、スクリプト内の関数名
    language: Optional[str] = None  # 担当がスクリプトのときの、推奨する言語（例: python）
    language_reason: Optional[str] = None  # 推奨する根拠
    inputs: tuple[str, ...] = ()  # 担当がスクリプトのときの、入力ファイル名（例: foo.json）
    outputs: tuple[str, ...] = ()  # 担当がスクリプトのときの、出力ファイル名
    tokens_now: int  # スクリプト化しない場合の消費
    tokens_after: Optional[int] = None  # 担当がスクリプトのときだけ。スクリプト化後の消費


def judge_usage_share(pct):
    if pct is None:
        return "未確認"
    if pct < SAFE_BELOW_PCT:
        return "安全"
    if pct < TIGHT_BELOW_PCT:
        return "逼迫"
    return "超過"


def percent_of(numerator, denominator):
    if numerator is None or not denominator:
        return None
    return 100 * numerator / denominator


def load_process_assignment_token_estimation(json_text):
    """JSON の文字列を検証し、Process の一覧にする。"""
    handlers = {handler.key: handler for handler in Handler}
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as error:
        raise SystemExit(f"JSON として読めない: {error}")
    items = data.get("processes")
    if not isinstance(items, list) or not items:
        raise SystemExit("processes は処理の配列（1 件以上）にする")
    processes = []
    for number, item in enumerate(items, 1):
        where = f"processes の {number} 件目"
        missing = {"title", "summary", "handler", "tokens_now"} - set(item)
        if missing:
            raise SystemExit(f"{where} に不足: {sorted(missing)}")
        if item["handler"] not in handlers:
            raise SystemExit(f"{where} の handler は {sorted(handlers)} のどれか: {item['handler']}")
        process = Process(
            **{
                **item,
                "handler": handlers[item["handler"]],
                "inputs": tuple(item.get("inputs", ())),
                "outputs": tuple(item.get("outputs", ())),
            }
        )
        validate(process, where)
        processes.append(process)
    check_language_per_command(processes)
    return processes


def check_language_per_command(processes):
    languages = {}
    for process in processes:
        if process.command and languages.setdefault(process.command, process.language) != process.language:
            raise SystemExit(f"{process.command} の処理の language が揃っていない: {languages[process.command]} と {process.language}")


def validate(process, where):
    scripted = process.handler is Handler.SCRIPT
    if scripted != (process.tokens_after is not None):
        raise SystemExit(f"{where}: tokens_after は担当がスクリプトの処理だけに指定する")
    if scripted and not (process.command and process.function and process.language and process.language_reason):
        raise SystemExit(f"{where}: 担当がスクリプトの処理は command・function・language・language_reason が必須")
    if not scripted and (process.language or process.language_reason):
        raise SystemExit(f"{where}: language / language_reason は担当がスクリプトの処理だけに指定する")
    if not scripted and (process.inputs or process.outputs):
        raise SystemExit(f"{where}: inputs / outputs は担当がスクリプトの処理だけに指定する")


def handler_text(process):
    label = f"{process.handler.mark} {process.handler.label}"
    return f"{label}（{process.command}）" if process.command else label


def after_tokens(process):
    # スクリプト化しない処理は、スクリプト化後も現状と同じ消費として数える
    return process.tokens_after if process.tokens_after is not None else process.tokens_now


def build_assignment_report(processes, measurement, runs_per_week, runs_per_month):
    now = sum(process.tokens_now for process in processes)
    after = sum(after_tokens(process) for process in processes)
    share_5h = lambda tokens: percent_of(tokens, measurement.max_5h_tokens)

    steps = [
        StepRow(
            number=number,
            title=process.title,
            summary=process.summary,
            handler=handler_text(process),
            language=process.language or "-",
            language_reason=process.language_reason or "-",
            tokens_now=format_thousand_tokens(process.tokens_now),
            tokens_after=format_thousand_tokens(process.tokens_after),
            saved=format_thousand_tokens(None if process.tokens_after is None else process.tokens_now - process.tokens_after),
            share_5h=format_percent(share_5h(after_tokens(process))),
        )
        for number, process in enumerate(processes, 1)
    ]
    total = TotalRow(
        tokens_now=format_thousand_tokens(now),
        tokens_after=format_thousand_tokens(after),
        saved=format_thousand_tokens(now - after),
        saved_ratio=f"{(now - after) / now:.0%}",
        share_5h=format_percent(share_5h(after)),
    )

    periods = [
        ("5h枠（1 回）", 1, measurement.max_5h_tokens, "過去最大の 5 時間ブロック"),
        (f"週次（週 {runs_per_week} 回）", runs_per_week, measurement.max_week_tokens, "過去最大の週"),
        (f"月間（月 {runs_per_month} 回）", runs_per_month, measurement.max_month_tokens, "過去最大の月"),
    ]
    usage = []
    for number, (period, runs, denominator, denominator_name) in enumerate(periods, 1):
        tokens = after * runs
        share = percent_of(tokens, denominator)
        usage.append(
            UsageRow(
                number=number,
                period=period,
                tokens=format_thousand_tokens(tokens, digits=0, missing=UNCONFIRMED),
                denominator_name=denominator_name,
                denominator_tokens=format_thousand_tokens(denominator, digits=0, missing=UNCONFIRMED),
                share=format_percent(share),
                verdict=judge_usage_share(share),
            )
        )
    verdict = max((row.verdict for row in usage), key=VERDICT_ORDER.index)
    return PlanReport(steps=steps, total=total, usage=usage, verdict=verdict)


def build_assignment_questions(verdict):
    return {
        "questions": [
            {
                "question": "この振り分けと言語で進めますか？言語を変える処理があれば「その他」で回答してください",
                "header": "振り分け",
                "multiSelect": False,
                "options": [
                    {
                        "label": "この振り分けと言語で進める（推奨）",
                        "description": f"消費の判定は {verdict}（5h枠・週次・月間のうち最も厳しいもの）",
                    },
                    {"label": "修正する", "description": "担当・言語・見積もりを直してから表を作り直す"},
                ],
            }
        ]
    }

