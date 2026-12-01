// 入出力ファイルの引数（--in-* / --out-* / --work-dir）の宣言と解決。skill-scripting の file_options.py と同じ規則。
// ファイル名から、引数名・既定のファイル名が決まる。
//   inputFile("lend_logs.json") → 引数名 --in-lend-logs-json、既定のファイル名（--work-dir の下）lend_logs.json
// parseFileArgs の結果は、ファイル名をキーに、解決済みのパス（個別の指定、なければ --work-dir の下の既定のファイル名）を返す。

import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";

export type FileOption = { fileName: string; direction: "in" | "out"; help: string };

export const inputFile = (fileName: string, help: string): FileOption => ({ fileName, direction: "in", help });
export const outputFile = (fileName: string, help: string): FileOption => ({ fileName, direction: "out", help });

export function optionName({ fileName, direction }: Pick<FileOption, "fileName" | "direction">): string {
  const [stem, ...extension] = fileName.split(".");
  return `${direction}-${stem.replaceAll("_", "-")}-${extension.join("-")}`;
}

export type ParsedFiles = { workDir: string | undefined; paths: Record<string, string> };

export function parseFileArgs(options: FileOption[], argv = process.argv.slice(2)): ParsedFiles {
  const { values } = parseArgs({
    args: argv,
    options: {
      "work-dir": { type: "string" },
      ...Object.fromEntries(options.map((option) => [optionName(option), { type: "string" as const }])),
    },
  });
  const workDir = values["work-dir"];
  const paths: Record<string, string> = {};
  for (const option of options) {
    const path = values[optionName(option)] ?? (workDir ? join(workDir, option.fileName) : undefined);
    if (!path) throw new Error(`--${optionName(option)} か --work-dir のどちらかを指定する`);
    if (option.direction === "out") mkdirSync(dirname(path), { recursive: true });
    paths[option.fileName] = path;
  }
  return { workDir, paths };
}

// そのまま実行できるコマンドを組み立てる。workDir があればそれだけ、なければ個別のパスを渡す。
export function buildCommand(scriptPath: string, workDir: string | undefined, files: [FileOption, string][]): string {
  const command = `node "${scriptPath}"`;
  if (workDir !== undefined) return `${command} --work-dir ${workDir}`;
  return command + files.map(([option, path]) => ` --${optionName(option)} ${path}`).join("");
}
