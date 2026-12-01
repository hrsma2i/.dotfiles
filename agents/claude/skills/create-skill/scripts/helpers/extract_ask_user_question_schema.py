"""Claude Code 同梱の型定義から AskUserQuestionInput の制約を取り出す。"""

import subprocess

DEFINITION = "export interface AskUserQuestionInput {"


def find_definition_file():
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip()
    return f"{root}/@anthropic-ai/claude-code/sdk-tools.d.ts"


def extract_block(text):
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(DEFINITION))
    end = next(i for i in range(start, len(lines)) if lines[i] == "}")
    return lines[start : end + 1]


def extract_ask_user_question_schema(out_ask_user_question_schema_d_ts):
    block = extract_block(open(find_definition_file(), encoding="utf-8").read())
    out_ask_user_question_schema_d_ts.parent.mkdir(parents=True, exist_ok=True)
    out_ask_user_question_schema_d_ts.write_text("\n".join(block) + "\n", encoding="utf-8")
