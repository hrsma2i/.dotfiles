"""処理の一覧を、最初の script の前の処理と、連続する script の処理のグループに分ける。"""

import json
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path

from helpers.handlers import Handler


@dataclass
class ScriptGroup:
    """連続する script の処理。1 つのスクリプトファイルになる。"""

    processes: list
    following: list = field(
        default_factory=list
    )  # このスクリプトの直後から、次のスクリプトの前までの、script 以外の処理

    @property
    def file_name(self) -> str:
        return Path(self.processes[0].command).name

    @property
    def outputs(self) -> list[str]:
        return list(
            dict.fromkeys(
                name for process in self.processes for name in process.outputs
            )
        )

    @property
    def inputs(self) -> list[str]:
        """グループの中で作られるファイルは、入力に数えない。"""
        return list(
            dict.fromkeys(
                name
                for process in self.processes
                for name in process.inputs
                if name not in self.outputs
            )
        )


def literal(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def split_processes(processes):
    """最初の script の前の処理と、連続する script の処理のグループに分ける。"""
    leading, groups = [], []
    for is_script, items in groupby(
        processes, key=lambda process: process.handler is Handler.SCRIPT
    ):
        items = list(items)
        if is_script:
            commands = {process.command for process in items}
            if len(commands) > 1:
                raise SystemExit(
                    f"連続する script の処理は、同じ command にまとめる: {sorted(commands)}"
                )
            groups.append(ScriptGroup(items))
        elif groups:
            groups[-1].following = items
        else:
            leading = items
    return leading, groups
