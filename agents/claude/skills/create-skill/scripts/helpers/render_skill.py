"""skill の内容（JSON）と処理の一覧から、SKILL.md・コマンド・補助の関数のソースを組み立てる。"""

from pathlib import Path

from helpers.script_groups import ScriptGroup, literal
from helpers.skill_content import render_steps_code, to_steps
from helpers.scripts_dir import SKILL_SCRIPTING_DIR
from skill_scripting.file_options import InputFile, OutputFile, build_command
from skill_scripting.instruction import render_instruction

# 生成するスクリプトの先頭に付ける、PEP 723 のインラインメタデータ。
# このファイル自身の行頭に書くと、uv が 2 つ目のメタデータとして読むので、行を組み立てて作る
SCRIPT_HEADER = "\n".join(
    [
        "#!/usr/bin/env python3",
        "# /// script",
        '# requires-python = ">=3.11"',
        '# dependencies = ["skill-scripting"]',
        "#",
        "# [tool.uv.sources]",
        f'# skill-scripting = {{ path = "{SKILL_SCRIPTING_DIR}" }}',
        "# ///",
        "",
    ]
)



def render_function(process) -> str:
    parameters = [f"{InputFile(name).variable}: Path" for name in process.inputs] + [
        f"{OutputFile(name).variable}: Path" for name in process.outputs
    ]
    return f'''def {process.function}({", ".join(parameters)}) -> None:
    """{process.summary}"""
    raise NotImplementedError({literal(process.title)})'''


def render_helper(process) -> str:
    return f'''"""{process.title}"""

from pathlib import Path


{render_function(process)}
'''


def render_call(process, group: ScriptGroup) -> str:
    arguments = [
        f"args.{OutputFile(name).variable if name in group.outputs else InputFile(name).variable}"
        for name in process.inputs
    ] + [f"args.{OutputFile(name).variable}" for name in process.outputs]
    return f"    {process.function}({', '.join(arguments)})"


def render_next_command(group: ScriptGroup, next_group) -> str:
    if next_group is None:
        return "None"
    anchor_files = group.outputs + group.inputs
    anchor = (
        f"args.{(OutputFile if group.outputs else InputFile)(anchor_files[0]).variable}.parent"
        if anchor_files
        else None
    )
    files = []
    for name in next_group.inputs:
        if name in group.outputs:
            value = f"args.{OutputFile(name).variable}"
        elif name in group.inputs:
            value = f"args.{InputFile(name).variable}"
        else:
            value = literal(f"<{name} のパス>")
        files.append(f"                (InputFile({literal(name)}), {value}),")
    for name in next_group.outputs:
        value = (
            f"{anchor} / {literal(name)}" if anchor else literal(f"<{name} の出力先>")
        )
        files.append(f"                (OutputFile({literal(name)}), {value}),")
    body = "\n".join(files)
    return f"""build_command(
            Path(__file__).parent / {literal(next_group.file_name)},
            args.work_dir,
            [
{body}
            ],
        )"""


def render_script(group: ScriptGroup, next_group, script_content: dict) -> str:
    summaries = "\n".join(
        f"- {process.title}: {process.summary}" for process in group.processes
    )
    imports = "\n".join(
        f"from helpers.{process.function} import {process.function}"
        for process in group.processes
    )
    help_texts = script_content["help"]
    option_lines = [
        f"    add_file_option(parser, InputFile({literal(name)}), help={literal(help_texts[name])})"
        for name in group.inputs
    ]
    option_lines += [
        f"    add_file_option(parser, OutputFile({literal(name)}), help={literal(help_texts[name])})"
        for name in group.outputs
    ]
    calls = "\n".join(render_call(process, group) for process in group.processes)
    steps = render_steps_code(script_content["steps"], 3)
    instruction_imports = "Rule, Step" if "Rule(" in steps else "Step"
    return f'''{SCRIPT_HEADER}"""次の処理をまとめて実行する。標準出力が、メイン claude への次の指示になる。

{summaries}
"""

from pathlib import Path

from skill_scripting.file_options import FileArgumentParser, InputFile, OutputFile, add_file_option, build_command
from skill_scripting.instruction import {instruction_imports}, render_instruction
{imports}


def main():
    parser = FileArgumentParser(description=__doc__)
{chr(10).join(option_lines)}
    args = parser.parse_args()

{calls}

    instruction = render_instruction(
        {literal(script_content["intro"])},
        (
{steps}
        ),
        next_command={render_next_command(group, next_group)},
    )
    print(instruction)


if __name__ == "__main__":
    main()
'''


def render_skill_md(content: dict, groups, language: str = "python") -> str:
    from helpers.render_skill_ts import TYPESCRIPT, build_node_command

    if language == TYPESCRIPT:
        allowed_tools = ", ".join(
            f'Bash(node "${{CLAUDE_SKILL_DIR}}/scripts/{group.file_name}" *)'
            for group in groups
        )
        build_first_command = build_node_command
    else:
        allowed_tools = ", ".join(
            f'Bash(uv run "${{CLAUDE_SKILL_DIR}}/scripts/{group.file_name}" *)'
            for group in groups
        )
        build_first_command = build_command
    first_command = None
    if groups:
        first = groups[0]
        first_command = build_first_command(
            Path("${CLAUDE_SKILL_DIR}/scripts") / first.file_name,
            None,
            [(InputFile(name), f"<{name} のパス>") for name in first.inputs]
            + [(OutputFile(name), f"<{name} の出力先>") for name in first.outputs],
        )
    skill_md = content["skill_md"]
    body = render_instruction(
        skill_md["intro"], to_steps(skill_md["steps"]), next_command=first_command
    )
    folded_description = "\n".join(
        f"  {line}" for line in content["description"].splitlines()
    )
    return f"---\nname: {content['name']}\ndescription: >-\n{folded_description}\nallowed-tools: {allowed_tools}\n---\n\n{body}\n"
