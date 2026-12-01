#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["skill-scripting"]
#
# [tool.uv.sources]
# skill-scripting = { path = "/Users/hiroshi.matsui/.dotfiles/agents/claude/skill-scripting" }
# ///
"""公式仕様を取得し、作る skill の内容（description、SKILL.md と各スクリプトの指示、オプションの説明）の JSON を、処理の一覧から書き換え前の形で出力する。

標準出力が、メイン claude への次の指示になる（skill-creator の呼び出し、公式仕様を読む、内容の JSON を書き換える、skill の生成）。
"""

import argparse
import json

from helpers import assignment_processes
from helpers.fetch_official_skill_spec import DEFAULT_URL, fetch_official_skill_spec
from helpers.script_groups import split_processes
from helpers.scripts_dir import SCRIPTS_DIR
from helpers.skill_content import build_prefilled_content
from skill_scripting.file_options import (
    FileArgumentParser,
    InputFile,
    OutputDirectory,
    OutputFile,
    add_file_option,
    build_command,
)
from skill_scripting.instruction import Rule, Step, render_instruction


def main():
    parser = FileArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    add_file_option(
        parser,
        InputFile("process_assignment_token_estimation.json"),
        help="処理ごとの担当とトークン消費の見積もり（command / function / inputs / outputs も使う）",
    )
    add_file_option(
        parser,
        InputFile("ask_user_question_schema.d.ts"),
        help="generate_assignment_table が保存した AskUserQuestion の型定義（次のスクリプトに渡す）",
    )
    add_file_option(
        parser,
        OutputFile("skill_content.json"),
        help="作る skill の内容の出力先（書き換える箇所は TODO）",
    )
    add_file_option(
        parser, OutputFile("official_skills_spec.md"), help="公式仕様の出力先"
    )
    add_file_option(
        parser,
        OutputFile("official_skills_spec_headings.md"),
        help="公式仕様の見出し一覧の出力先",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help="取得する公式仕様の Markdown の URL（既定: skills の仕様）",
    )
    parser.add_argument("--skill-name", required=True, help="作る skill の名前")
    args = parser.parse_args()

    processes = assignment_processes.load_process_assignment_token_estimation(
        args.in_process_assignment_token_estimation_json.read_text(encoding="utf-8")
    )
    leading, groups = split_processes(processes)
    args.out_skill_content_json.write_text(
        json.dumps(
            build_prefilled_content(args.skill_name, leading, groups),
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    fetch_official_skill_spec(
        args.out_official_skills_spec_md,
        args.out_official_skills_spec_headings_md,
        args.url,
    )

    output_dir = args.out_skill_content_json.parent
    generate_command = build_command(
        SCRIPTS_DIR / "generate_skill.py",
        args.work_dir,
        [
            (
                InputFile("process_assignment_token_estimation.json"),
                args.in_process_assignment_token_estimation_json,
            ),
            (InputFile("skill_content.json"), args.out_skill_content_json),
            (
                InputFile("ask_user_question_schema.d.ts"),
                args.in_ask_user_question_schema_d_ts,
            ),
            (OutputDirectory("skill"), output_dir / "skill"),
        ],
    )
    instruction = render_instruction(
        f"公式仕様を取得し、skill の内容の JSON を {args.out_skill_content_json} に出力した。TODO を書き換えて、skill を生成する。",
        (
            Step(
                "skill の内容を書く",
                rules=(
                    Rule(
                        "準備",
                        rules=(
                            "anthropic-skills:skill-creator を呼び、標準の進め方（設計・テスト）に従う",
                            f"公式仕様 {args.out_official_skills_spec_md} は全文を読まない。見出し一覧 {args.out_official_skills_spec_headings_md} から frontmatter と文字列置換の節を選び、Read の offset / limit で読む",
                            "公式仕様の使えるパラメータは可能な限り活用する",
                        ),
                    ),
                    Rule(
                        f"{args.out_skill_content_json} の `TODO` を書き換える（キーと構造は変えない）",
                        rules=(
                            "description は TRIGGER when / DO NOT TRIGGER when を明示し、250 文字以内で、関連しそうな場面を広めに挙げて pushy に書く。複数条件は and / or を明記する",
                            "SKILL.md には、最初の script の前の処理だけを書く。後続の詳細は、各スクリプトの steps に書く",
                            "intro は、その指示の目的を 1 文で書く",
                            "help は、そのファイルが何かを 1 文で書く",
                            "ステップ名は本質的かつ簡潔に短くする。詳細は `rules`（番号なしの箇条書き）に足し、さらに分けた方がよければ `children` で子ステップにする",
                        ),
                    ),
                ),
            ),
        ),
        next_command=generate_command,
    )
    print(instruction)


if __name__ == "__main__":
    main()
