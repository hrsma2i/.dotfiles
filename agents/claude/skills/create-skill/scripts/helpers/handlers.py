"""処理の担当。"""

from enum import Enum


class Handler(Enum):
    # 表では行に色を付けられないので、担当の先頭に色マークを付けて区別する
    SCRIPT = ("script", "スクリプト", "🟪")
    CLAUDE_P = ("claude_p", "claude -p", "🟠")
    MAIN_CLAUDE = ("main_claude", "メイン claude", "🟧")
    SKILL_MD = ("skill_md", "SKILL.md", "⬜")
    USER = ("user", "ユーザー", "🟦")

    def __init__(self, key, label, mark):
        self.key = key
        self.label = label
        self.mark = mark
