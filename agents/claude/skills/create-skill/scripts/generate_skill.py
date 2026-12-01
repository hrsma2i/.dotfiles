#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["skill-scripting"]
#
# [tool.uv.sources]
# skill-scripting = { path = "/Users/hiroshi.matsui/.dotfiles/agents/claude/skill-scripting" }
# ///
"""skill の内容（JSON）を検査し、作る skill の SKILL.md、コマンド、補助の関数を生成する。

検査に通らなければ、直す箇所を出力する。標準出力が、メイン claude への次の指示になる（関数本体を埋める、診断の確認、報告）。
"""

import argparse
import json

from helpers import assignment_processes
from helpers import render_skill, render_skill_ts
from helpers.render_skill_ts import TYPESCRIPT
from helpers.script_groups import split_processes
from helpers.scripts_dir import SCRIPTS_DIR
from helpers.skill_content import find_problems
from skill_scripting.file_options import (
    FileArgumentParser,
    InputFile,
    OutputDirectory,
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
        InputFile("skill_content.json"),
        help="作る skill の内容（prepare_skill_content が出力し、TODO を書き換えたもの）",
    )
    add_file_option(
        parser,
        InputFile("ask_user_question_schema.d.ts"),
        help="generate_assignment_table が保存した AskUserQuestion の型定義（執筆の指示でパスを案内する）",
    )
    add_file_option(
        parser,
        OutputDirectory("skill"),
        help="生成した skill の出力先（SKILL.md と scripts/ ができる）",
    )
    args = parser.parse_args()

    processes = assignment_processes.load_process_assignment_token_estimation(
        args.in_process_assignment_token_estimation_json.read_text(encoding="utf-8")
    )
    languages = {process.language for process in processes if process.language}
    unsupported = sorted(languages - {"python", TYPESCRIPT})
    if unsupported:
        raise SystemExit(f"スクリプトの生成は python と {TYPESCRIPT} だけに対応している。未対応の言語: {unsupported}")
    if len(languages) > 1:
        raise SystemExit(f"スクリプトの言語は 1 つに揃える: {sorted(languages)}")
    language = next(iter(languages), "python")
    is_typescript = language == TYPESCRIPT
    _, groups = split_processes(processes)
    content = json.loads(args.in_skill_content_json.read_text(encoding="utf-8"))

    problems = find_problems(content, groups)
    if problems:
        rerun_command = build_command(
            SCRIPTS_DIR / "generate_skill.py",
            args.work_dir,
            [
                (file_option, getattr(args, file_option.variable))
                for file_option in parser.file_options
            ],
        )
        print(
            render_instruction(
                f"{args.in_skill_content_json} に直す箇所がある。",
                (
                    Step("次の問題を直す", rules=tuple(problems)),
                    Step(
                        "再実行する",
                        rules=(f"`{rerun_command}` を実行し、その標準出力の指示に従う",),
                    ),
                ),
                next_command=None,
            )
        )
        return

    scripts_dir = args.out_skill_dir / "scripts"
    helpers_dir = scripts_dir / "helpers"
    helpers_dir.mkdir(parents=True, exist_ok=True)
    renderer = render_skill_ts if is_typescript else render_skill
    extension = "ts" if is_typescript else "py"
    if not is_typescript:
        (helpers_dir / "__init__.py").touch()
    skill_md = args.out_skill_dir / "SKILL.md"
    skill_md.write_text(render_skill.render_skill_md(content, groups, language), encoding="utf-8")
    script_contents = {script["file"]: script for script in content["scripts"]}
    script_files = []
    for index, group in enumerate(groups):
        next_group = groups[index + 1] if index + 1 < len(groups) else None
        script_file = scripts_dir / group.file_name
        script_file.write_text(
            renderer.render_script(group, next_group, script_contents[group.file_name]),
            encoding="utf-8",
        )
        script_files.append(script_file)
        for process in group.processes:
            (helpers_dir / f"{process.function}.{extension}").write_text(
                renderer.render_helper(process), encoding="utf-8"
            )

    instruction = render_instruction(
        f"skill を {args.out_skill_dir} に生成した。関数本体を埋めて、仕上げる。",
        (
            Step(
                "生成されたファイルを確認する",
                rules=(
                    f"{skill_md}: 最初の指示と、最初に実行するコマンドを生成済み",
                    f"{helpers_dir}: 処理ごとの関数（補助）を 1 ファイル 1 関数で生成済み。`NotImplementedError` が埋める箇所",
                    *(
                        f"{script_file}: コマンド（連続する script の処理をまとめて呼ぶ）を生成済み"
                        for script_file in script_files
                    ),
                ),
            ),
            Step(
                "関数本体を埋める",
                rules=(
                    Rule(
                        "スクリプト",
                        rules=(
                            "`helpers/` の各関数の `NotImplementedError` を、処理の本体に置き換える。補助（関数・テンプレート）は `helpers/` に、コマンド（引数の解釈と呼び出し、標準出力の指示）は `scripts/` 直下に置く",
                            "出力ファイルのテンプレートは、`scripts/helpers/templates/` にファイルごとに分け、中身が分かる引数（型）の関数にする",
                            f"質問 JSON はスクリプトで生成する。制約は型定義 {args.in_ask_user_question_schema_d_ts} にあり、値を SKILL.md やコメントに写さない",
                            "人間に読みやすく書き、関数名・変数名は役割が分かる名前にする。コメントは設計理由だけにする",
                        ),
                    ),
                ),
            ),
            Step(
                "frontmatter の型エラーを確認する",
                rules=(
                    f"`{skill_md.resolve()}` を IDE で開いてから getDiagnostics を呼ぶ（開いていないと空配列が返り、未チェックと区別できない）",
                    "エラーがあれば直す",
                ),
            ),
            Step("作成した skill の内容をユーザーに報告する"),
        ),
        next_command=None,
    )
    print(instruction)


if __name__ == "__main__":
    main()
