"""作る skill の内容（description、SKILL.md と各スクリプトの指示、オプションの説明）を表す JSON の読み書きと検査。

形:
{"name": ..., "description": ..., "skill_md": {"intro": ..., "steps": [...]},
 "scripts": [{"file": "xxx.py", "intro": ..., "steps": [...], "help": {"ファイル名": "説明"}}]}
step は {"title": ..., "rules": [文字列 | {"text": ..., "rules": [...]}], "children": [step]}。
"""

from skill_scripting.instruction import Rule, Step

from helpers.script_groups import ScriptGroup, literal

MAX_DESCRIPTION_CHARS = 250
REQUIRED_MARKERS = ["TRIGGER when", "DO NOT TRIGGER when"]
PLACEHOLDER = "TODO"


def process_steps(processes) -> list[dict]:
    return [
        {"title": process.title, "rules": [process.summary]} for process in processes
    ] or [{"title": "完了を報告する"}]


def build_prefilled_content(skill_name: str, leading, groups: list[ScriptGroup]) -> dict:
    """処理の一覧から作った、書き換え前の内容。書き換える箇所には TODO を入れる。"""
    return {
        "name": skill_name,
        "description": PLACEHOLDER,
        "skill_md": {
            "intro": f"{skill_name} の処理を始める。",
            "steps": process_steps(leading),
        },
        "scripts": [
            {
                "file": group.file_name,
                "intro": PLACEHOLDER,
                "steps": process_steps(group.following),
                "help": {name: PLACEHOLDER for name in group.inputs + group.outputs},
            }
            for group in groups
        ],
    }


def collect_strings(value, path: str = ""):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from collect_strings(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from collect_strings(child, f"{path}[{index}]")


def find_problems(content: dict, groups: list[ScriptGroup]) -> list[str]:
    problems = []
    description = content.get("description", "")
    if len(description) > MAX_DESCRIPTION_CHARS:
        problems.append(
            f"description が {len(description)} 文字で {MAX_DESCRIPTION_CHARS} 文字を超えている"
        )
    problems += [
        f"description に「{marker}」がない"
        for marker in REQUIRED_MARKERS
        if marker not in description
    ]
    problems += [
        f"{path} が {PLACEHOLDER} のまま"
        for path, text in collect_strings(content)
        if text.strip() == PLACEHOLDER
    ]
    expected = {group.file_name: group for group in groups}
    actual = {script.get("file"): script for script in content.get("scripts", [])}
    if set(expected) != set(actual):
        problems.append(
            f"scripts の file が処理の一覧と合わない（期待: {sorted(expected)}、実際: {sorted(map(str, actual))}）"
        )
    for file_name, group in expected.items():
        missing = [
            name
            for name in group.inputs + group.outputs
            if name not in actual.get(file_name, {}).get("help", {})
        ]
        if missing:
            problems.append(f"scripts[{file_name}].help に {missing} の説明がない")
    return problems


def to_rules(rules: list) -> tuple:
    return tuple(
        rule if isinstance(rule, str) else Rule(rule["text"], rules=to_rules(rule.get("rules", [])))
        for rule in rules
    )


def to_steps(steps: list[dict]) -> tuple[Step, ...]:
    return tuple(
        Step(
            step["title"],
            rules=to_rules(step.get("rules", [])),
            children=to_steps(step.get("children", [])),
        )
        for step in steps
    )


def rules_code(rules: list, depth: int) -> str:
    pad = "    " * depth
    lines = []
    for rule in rules:
        if isinstance(rule, str):
            lines.append(f"{pad}{literal(rule)},")
        else:
            lines.append(
                f"{pad}Rule(\n{pad}    {literal(rule['text'])},\n{pad}    rules=(\n"
                f"{rules_code(rule.get('rules', []), depth + 2)}\n{pad}    ),\n{pad}),"
            )
    return "\n".join(lines)


def render_steps_code(steps: list[dict], depth: int) -> str:
    """Step の並びを、生成するスクリプトの引数に書く Python のソースにする。"""
    pad = "    " * depth
    blocks = []
    for step in steps:
        parts = [f"{pad}    {literal(step['title'])},"]
        if step.get("rules"):
            parts.append(f"{pad}    rules=(\n{rules_code(step['rules'], depth + 2)}\n{pad}    ),")
        if step.get("children"):
            parts.append(
                f"{pad}    children=(\n{render_steps_code(step['children'], depth + 2)}\n{pad}    ),"
            )
        blocks.append(f"{pad}Step(\n" + "\n".join(parts) + f"\n{pad}),")
    return "\n".join(blocks)
