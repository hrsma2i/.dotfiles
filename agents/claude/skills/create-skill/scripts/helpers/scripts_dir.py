"""この skill の scripts/ ディレクトリ。次に実行するスクリプトのコマンドを、指示の文字列に埋め込むために使う。"""

from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
# 生成する skill のスクリプトが、依存として参照する共通パッケージ（このスクリプトの 3 つ上のフォルダの skill-scripting）
SKILL_SCRIPTING_DIR = SCRIPTS_DIR.parents[2] / "skill-scripting"
# node（TypeScript）で生成するスクリプトが import する、skill-scripting の TypeScript 版
SKILL_SCRIPTING_TS_DIR = SCRIPTS_DIR.parents[2] / "skill-scripting-ts"
