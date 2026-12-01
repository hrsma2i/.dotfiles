"""複数行の文字列にインデントを付ける。1 行目にも付けるかを引数で選べる（テンプレートの行頭に空白を書いて埋め込むとき用）。"""


def indent_text(text: str, count: int, char: str = " ", indent_first_line: bool = True) -> str:
    prefix = char * count
    lines = text.split("\n")
    return "\n".join(
        prefix + line if line.strip() and (number > 0 or indent_first_line) else line
        for number, line in enumerate(lines)
    )
