"""node（TypeScript）の skill のスクリプト・補助の関数のソースを組み立てる。Python 版（render_skill.py）と同じ構成を TypeScript で出す。"""

import json
import re
from pathlib import Path
from typing import Optional

from helpers.script_groups import ScriptGroup, literal
from helpers.scripts_dir import SKILL_SCRIPTING_TS_DIR
from skill_scripting.file_options import FileOption, InputFile, OutputFile

TYPESCRIPT = "node（TypeScript）"


def build_node_command(script_path: Path, work_dir: Optional[Path], files: list[tuple[FileOption, Path]]) -> str:
    """skill_scripting の build_command の node 版。TypeScript 側の buildCommand と同じ形を出す。"""
    command = f'node "{script_path}"'
    if work_dir is not None:
        return f"{command} --work-dir {work_dir}"
    return command + "".join(f" {file_option.option} {path}" for file_option, path in files)


def parameter_name(file_option: FileOption) -> str:
    """ファイル名から TypeScript の引数名を作る（例: out_lend_logs_json → outLendLogsJson）。"""
    head, *tail = re.split(r"[^0-9A-Za-z]+", file_option.variable)
    return head + "".join(word.capitalize() for word in tail if word)


def render_function(process) -> str:
    parameters = [f"{parameter_name(InputFile(name))}: string" for name in process.inputs] + [
        f"{parameter_name(OutputFile(name))}: string" for name in process.outputs
    ]
    return f'''// {process.summary}
export async function {process.function}({", ".join(parameters)}): Promise<void> {{
  throw new Error("未実装: " + {literal(process.title)});
}}'''


def render_helper(process) -> str:
    return f"// {process.title}\n\n{render_function(process)}\n"


def render_call(process) -> str:
    arguments = [f'paths[{literal(name)}]' for name in process.inputs + process.outputs]
    return f"await {process.function}({', '.join(arguments)});"


def render_next_command(group: ScriptGroup, next_group) -> str:
    if next_group is None:
        return "null"
    anchor_files = group.outputs + group.inputs
    anchor = f"dirname(paths[{literal(anchor_files[0])}])" if anchor_files else None
    files = []
    for name in next_group.inputs:
        value = f"paths[{literal(name)}]" if name in group.outputs + group.inputs else literal(f"<{name} のパス>")
        files.append(f"    [inputFile({literal(name)}, \"\"), {value}],")
    for name in next_group.outputs:
        value = f"join({anchor}, {literal(name)})" if anchor else literal(f"<{name} の出力先>")
        files.append(f"    [outputFile({literal(name)}, \"\"), {value}],")
    body = "\n".join(files)
    return f"""buildCommand(join(import.meta.dirname, {literal(next_group.file_name)}), workDir, [
{body}
  ])"""


def render_script(group: ScriptGroup, next_group, script_content: dict) -> str:
    summaries = "\n".join(f"// - {process.title}: {process.summary}" for process in group.processes)
    imports = "\n".join(
        f'import {{ {process.function} }} from "./helpers/{process.function}.ts";' for process in group.processes
    )
    help_texts = script_content["help"]
    options = [f"  inputFile({literal(name)}, {literal(help_texts[name])})," for name in group.inputs] + [
        f"  outputFile({literal(name)}, {literal(help_texts[name])})," for name in group.outputs
    ]
    calls = "\n".join(render_call(process) for process in group.processes)
    steps = json.dumps(script_content["steps"], ensure_ascii=False, indent=2)
    return f'''// 次の処理をまとめて実行する。標準出力が、メイン claude への次の指示になる。
{summaries}

import {{ dirname, join }} from "node:path";
import {{ buildCommand, inputFile, outputFile, parseFileArgs }} from "{SKILL_SCRIPTING_TS_DIR}/file_options.ts";
import {{ renderInstruction, type Step }} from "{SKILL_SCRIPTING_TS_DIR}/instruction.ts";
{imports}

const {{ workDir, paths }} = parseFileArgs([
{chr(10).join(options)}
]);

{calls}

const steps: Step[] = {steps};

console.log(renderInstruction({literal(script_content["intro"])}, steps, {render_next_command(group, next_group)}));
'''
