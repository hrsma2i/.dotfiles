"""メイン claude への指示（SKILL.md、スクリプトの標準出力）を、決まった形で組み立てる。

形: 最上位のステップは processes の処理の粒度。子ステップは親の番号を付けず、1. から振る。
ルールや基準は、対応するステップの子として、番号なしの箇条書きにする。最後に、次に実行するスクリプトと、その標準出力に従うことを必ず書く。
"""

from dataclasses import dataclass
from typing import Optional

from skill_scripting.indent_text import indent_text

INDENT_WIDTH = 3


@dataclass(frozen=True)
class Rule:
    """番号なしの箇条書き 1 行。子の rules でネストできる。"""

    text: str
    rules: tuple["Rule | str", ...] = ()


@dataclass(frozen=True)
class Step:
    title: str
    rules: tuple[Rule | str, ...] = ()  # 番号なしの箇条書き
    blocks: tuple[str, ...] = ()  # 表やコードブロックなど、そのまま埋め込む複数行の内容
    children: tuple["Step", ...] = ()


def render_rules(rules: tuple[Rule | str, ...], width: int) -> list[str]:
    lines = []
    for rule in rules:
        rule = Rule(rule) if isinstance(rule, str) else rule
        lines.append(indent_text(f"- {rule.text}", width))
        lines += render_rules(rule.rules, width + 2)
    return lines


def render_steps(steps: tuple[Step, ...], depth: int = 0) -> str:
    lines = []
    prefix = " " * (INDENT_WIDTH * depth)
    for number, step in enumerate(steps, 1):
        lines.append(f"{prefix}{number}. {step.title}")
        lines += render_rules(step.rules, INDENT_WIDTH * (depth + 1))
        for block in step.blocks:
            lines.append("")
            lines.append(indent_text(block.rstrip("\n"), INDENT_WIDTH * (depth + 1)))
        if step.children:
            lines.append(render_steps(step.children, depth + 1))
    return "\n".join(lines)


def render_instruction(intro: str, steps: tuple[Step, ...], *, next_command: Optional[str]) -> str:
    """next_command は省略できない。最後のスクリプトは None を渡し、完了の報告を最後のステップに書く。"""
    if next_command is not None:
        steps = steps + (
            Step(
                "次のスクリプトを実行する",
                rules=(f"`{next_command}` を実行し、その標準出力の指示に従う",),
            ),
        )
    return f"{intro}\n\n{render_steps(steps)}"
