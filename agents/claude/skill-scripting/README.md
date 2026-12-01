skill のスクリプトで共通に使う部品。標準ライブラリだけで動く。

- `file_options`: `--in-*` / `--out-*` / `--work-dir` の宣言と解決（`FileArgumentParser`、`InputFile`、`OutputFile`、`add_file_option`）
- `instruction`: メイン claude への指示の組み立て（`Step`、`Rule`、`render_instruction`）
- `indent_text`: 複数行の文字列のインデント

各スクリプトは、PEP 723 のインラインメタデータで依存を宣言し、`uv run` で実行する。
