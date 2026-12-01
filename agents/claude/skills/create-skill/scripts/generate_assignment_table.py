#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["skill-scripting"]
#
# [tool.uv.sources]
# skill-scripting = { path = "/Users/hiroshi.matsui/.dotfiles/agents/claude/skill-scripting" }
# ///
"""処理ごとの担当とトークン消費の見積もり（JSON）を検証し、振り分け表と、ユーザーへの質問 JSON を生成する。

あわせて、トークン実績の集計と、AskUserQuestion の型定義の保存を行う。
標準出力が、メイン claude への次の指示になる（振り分け表の表示、ユーザーへの質問、skill の内容の作成）。
"""

import argparse
import json

from helpers import assignment_processes
from helpers.extract_ask_user_question_schema import extract_ask_user_question_schema
from skill_scripting.file_options import FileArgumentParser, InputFile, OutputFile, add_file_option, build_command
from skill_scripting.instruction import Rule, Step, render_instruction
from helpers.measure_token_usage import measure_token_usage
from helpers.scripts_dir import SCRIPTS_DIR
from helpers.templates.plan_md import plan_md

LANGUAGE_CHOICES = Rule(
    "選択肢は 4 つまで。次の例から、内容に合う 4 つを選ぶ。ここに無い言語は、ユーザーが「その他」で回答できる",
    rules=(
        "python: 標準ライブラリだけで書けるなら依存なしで動く。JSON・ファイル処理やデータ集計に向く",
        "node（TypeScript）: ユーザーが使っているログイン済み Chrome を CDP で操作したい処理。Google Apps Script（clasp）や Next.js など、TypeScript の資産があるとき",
        "bash: gcloud などの CLI をつなぐだけの薄い処理。複雑な分岐やデータ処理には向かない",
        "go: 並列化や速度が求められる処理。単一バイナリで配布したいとき",
        "swift: OCR（Vision）など、Apple のフレームワークが要る処理。iOS・macOS アプリとの連携",
        "DuckDB（SQL）: CSV など表データの集計・結合",
    ),
)


def main():
    parser = FileArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_file_option(parser, InputFile("process_assignment_token_estimation.json"), help="処理ごとの担当とトークン消費の見積もり")
    add_file_option(parser, OutputFile("assignment_plan.md"), help="振り分け表の出力先")
    add_file_option(parser, OutputFile("ask_user_question_schema.d.ts"), help="AskUserQuestion の型定義の出力先")
    parser.add_argument("--session-id", help="現状の 1 回分として数えるセッション ID（jsonl のファイル名）。未指定なら 1 回分は未確認")
    parser.add_argument("--runs-per-month", type=int, default=4, help="月の想定実行回数（既定 4、未確認の仮定）")
    parser.add_argument("--runs-per-week", type=int, default=1, help="週の想定実行回数（既定 1、未確認の仮定）")
    args = parser.parse_args()

    processes = assignment_processes.load_process_assignment_token_estimation(
        args.in_process_assignment_token_estimation_json.read_text(encoding="utf-8")
    )

    measurement = measure_token_usage(args.session_id)
    extract_ask_user_question_schema(args.out_ask_user_question_schema_d_ts)

    report = assignment_processes.build_assignment_report(processes, measurement, args.runs_per_week, args.runs_per_month)
    markdown = plan_md(report)
    args.out_assignment_plan_md.write_text(markdown, encoding="utf-8")

    assignment_questions = assignment_processes.build_assignment_questions(report.verdict)
    rerun_command = build_command(
        SCRIPTS_DIR / "generate_assignment_table.py",
        args.work_dir,
        [(file_option, getattr(args, file_option.variable)) for file_option in parser.file_options],
    )
    output_dir = args.out_assignment_plan_md.parent
    content_command = (
        build_command(
            SCRIPTS_DIR / "prepare_skill_content.py",
            args.work_dir,
            [
                (InputFile("process_assignment_token_estimation.json"), args.in_process_assignment_token_estimation_json),
                (InputFile("ask_user_question_schema.d.ts"), args.out_ask_user_question_schema_d_ts),
                (OutputFile("skill_content.json"), output_dir / "skill_content.json"),
                (OutputFile("official_skills_spec.md"), output_dir / "official_skills_spec.md"),
                (OutputFile("official_skills_spec_headings.md"), output_dir / "official_skills_spec_headings.md"),
            ],
        )
        + ' --skill-name <skill 名>'
    )

    instruction = render_instruction(
        "振り分けとスクリプトの言語を順に確認して、skill の内容を作成する。",
        (
            Step(
                "振り分け表をユーザーに表示する",
                rules=(
                    "ツールの出力はユーザーに見えない。次の表を、手を入れずに返答のテキストとして貼る",
                    f"{args.out_assignment_plan_md} にも保存済み",
                ),
                blocks=(markdown,),
            ),
            Step(
                "振り分けを質問する",
                rules=(
                    "表を返答に貼ってから呼ぶ（同じ返答の中で、表の後に AskUserQuestion を呼ぶ）",
                    "質問 JSON は手を入れずに AskUserQuestion に渡す",
                ),
                blocks=("```json\n" + json.dumps(assignment_questions, ensure_ascii=False, indent=2) + "\n```",),
            ),
            Step(
                "回答を反映する",
                rules=(
                    f"「修正する」が選ばれたら、{args.in_process_assignment_token_estimation_json} を直して `{rerun_command}` を再実行し、表と質問を出し直す",
                    "「この振り分けで進める」が選ばれたら、次の手順に進む",
                ),
            ),
            Step(
                "スクリプトの言語を質問する",
                rules=(
                    "振り分けの内容から推奨を決め、AskUserQuestion で質問する。推奨を先頭に置き、末尾に「（推奨）」を付けて、理由を description に書く",
                    LANGUAGE_CHOICES,
                    "回答は、この後のスクリプトの言語として使う",
                ),
            ),
        ),
        next_command=content_command,
    )
    print(instruction)


if __name__ == "__main__":
    main()
