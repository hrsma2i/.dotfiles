"""plan の出力ファイル（分担表と、期間ごとの消費の Markdown）。"""

from dataclasses import dataclass


# 各フィールドは、表にそのまま入る整形済みの文字列。作る側が format_thousand_tokens・percent で整形して渡す
@dataclass(frozen=True)
class StepRow:
    """分担表の 1 行（1 手順）。"""

    number: int
    title: str
    summary: str
    handler: str  # 色マークと担当名。コマンドがあれば添える
    language: str  # 推奨する言語。スクリプト化しない手順は「-」
    language_reason: str  # 推奨の根拠。スクリプト化しない手順は「-」
    tokens_now: str
    tokens_after: str  # スクリプト化しない手順は「-」
    saved: str  # スクリプト化しない手順は「-」
    share_5h: str  # スクリプト化後の消費の 5h枠に対する割合。分母が無ければ「未確認」


@dataclass(frozen=True)
class TotalRow:
    """分担表の合計行（1 回分）。"""

    tokens_now: str
    tokens_after: str
    saved: str
    saved_ratio: str
    share_5h: str


@dataclass(frozen=True)
class UsageRow:
    """期間ごとの消費の 1 行。"""

    number: int
    period: str  # 例: 月間（月 4 回）
    tokens: str  # 期間内のスクリプト化後の消費。実測が無ければ「未確認」
    denominator_name: str  # 分母にした期間（上限の代用）
    denominator_tokens: str
    share: str  # 消費の分母に対する割合
    verdict: str  # 安全・逼迫・超過・未確認


@dataclass(frozen=True)
class PlanReport:
    """plan の結果。分担表と、期間ごとの消費。"""

    steps: list[StepRow]
    total: TotalRow
    usage: list[UsageRow]
    verdict: str  # usage の判定のうち最も厳しいもの


UNCONFIRMED = "未確認"


def format_thousand_tokens(tokens: int | None, digits: int = 1, missing: str = "-") -> str:
    return missing if tokens is None else f"{tokens / 1000:.{digits}f}k"


def format_percent(value: float | None) -> str:
    return UNCONFIRMED if value is None else f"{value:.1f}%"


def table_row(*cells) -> str:
    return "| " + " | ".join(str(cell) for cell in cells) + " |\n"


def table_separator(columns: int) -> str:
    return "|" + "---|" * columns + "\n"


def step_table(steps: list[StepRow], total: TotalRow) -> str:
    rows = table_row("#", "処理", "概要", "担当", "言語（推奨）", "言語の根拠", "トークン消費（現状）", "スクリプト化後", "5h枠の消費割合", "節約分")
    rows += table_separator(10)
    for step in steps:
        rows += table_row(step.number, step.title, step.summary, step.handler, step.language, step.language_reason, step.tokens_now, step.tokens_after, step.share_5h, step.saved)
    rows += table_row(
        "", "1 回の合計", "トークン数はすべて未確認の見積もり", "", "", "",
        total.tokens_now, total.tokens_after, total.share_5h, f"{total.saved}（{total.saved_ratio}）",
    )  # fmt: skip
    return rows


def usage_table(usage: list[UsageRow]) -> str:
    rows = table_row("#", "期間", "スクリプト化後のトークン", "分母（上限の代用）", "分母のトークン", "消費割合", "判定")
    rows += table_separator(7)
    for row_data in usage:
        rows += table_row(row_data.number, row_data.period, row_data.tokens, row_data.denominator_name, row_data.denominator_tokens, row_data.share, row_data.verdict)
    return rows


def plan_md(report: PlanReport) -> str:
    return f"""\
{step_table(report.steps, report.total)}
{usage_table(report.usage)}"""
