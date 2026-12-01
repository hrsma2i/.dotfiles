"""入出力ファイルの引数（--in-* / --out-* / --work-dir）の宣言と解決。

ファイル名から、引数名・変数名・既定のファイル名が決まる。
  add_file_option(parser, InputFile("process_assignment_token_estimation.json"), help="…")
    引数名: --in-process-assignment-token-estimation-json
    変数名: args.in_process_assignment_token_estimation_json
    既定のファイル名（--work-dir の下）: process_assignment_token_estimation.json
parse_args() の結果は、各変数が、解決済みのパス（個別の指定、なければ --work-dir の下の既定のファイル名）に上書きされる。
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Optional


@dataclass(frozen=True)
class FileOption:
    file_name: str  # 例: process_assignment_token_estimation.json、ask_user_question_schema.d.ts
    direction: ClassVar[str]

    @property
    def _stem_and_extension(self) -> tuple[str, str]:
        stem, _, extension = self.file_name.partition(".")
        return stem, extension

    @property
    def option(self) -> str:
        stem, extension = self._stem_and_extension
        return f"--{self.direction}-{stem.replace('_', '-')}-{extension.replace('.', '-')}"

    @property
    def variable(self) -> str:
        stem, extension = self._stem_and_extension
        return f"{self.direction}_{stem}_{extension.replace('.', '_')}"


class InputFile(FileOption):
    direction = "in"


class OutputFile(FileOption):
    direction = "out"


class OutputDirectory(FileOption):
    """出力先のディレクトリ。file_name は拡張子のない名前（例: skill）。引数名は --out-skill-dir、既定は --work-dir の下の skill/。"""

    direction = "out"

    @property
    def option(self) -> str:
        return f"--out-{self.file_name.replace('_', '-')}-dir"

    @property
    def variable(self) -> str:
        return f"out_{self.file_name}_dir"


class FileArgumentParser(argparse.ArgumentParser):
    """--work-dir を持ち、parse_args() で入出力ファイルのパスを解決する。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.file_options: list[FileOption] = []
        self.add_argument(
            "--work-dir",
            type=Path,
            default=None,
            help="--in-* / --out-* を省略したときに、既定のファイル名で読み書きするディレクトリ",
        )

    def parse_args(self, *args, **kwargs):
        namespace = super().parse_args(*args, **kwargs)
        for file_option in self.file_options:
            path = getattr(namespace, file_option.variable)
            if path is None:
                if namespace.work_dir is None:
                    self.error(f"{file_option.option} か --work-dir のどちらかを指定する")
                path = namespace.work_dir / file_option.file_name
            if isinstance(file_option, OutputDirectory):
                path.mkdir(parents=True, exist_ok=True)
            elif file_option.direction == "out":
                path.parent.mkdir(parents=True, exist_ok=True)
            setattr(namespace, file_option.variable, path)
        return namespace


def add_file_option(parser: FileArgumentParser, file_option: FileOption, *, help: str) -> None:
    parser.add_argument(file_option.option, type=Path, default=None, help=help)
    parser.file_options.append(file_option)


def build_command(script_path: Path, work_dir: Optional[Path], files: list[tuple[FileOption, Path]]) -> str:
    """そのまま実行できるコマンドを組み立てる。--work-dir があればそれだけ、なければ個別のパスを渡す。"""
    command = f'uv run "{script_path}"'
    if work_dir is not None:
        return f"{command} --work-dir {work_dir}"
    return command + "".join(f" {file_option.option} {path}" for file_option, path in files)
