// メイン claude への指示（SKILL.md、スクリプトの標準出力）を、決まった形で組み立てる。skill-scripting の instruction.py と同じ形を出す。
// 最上位のステップは processes の処理の粒度。子ステップは親の番号を付けず、1. から振る。
// ルールや基準は、対応するステップの子として、番号なしの箇条書きにする。最後に、次に実行するスクリプトと、その標準出力に従うことを必ず書く。

const INDENT_WIDTH = 3;

export type Rule = string | { text: string; rules?: Rule[] };

export type Step = {
  title: string;
  rules?: Rule[];
  blocks?: string[]; // 表やコードブロックなど、そのまま埋め込む複数行の内容
  children?: Step[];
};

export function indentText(text: string, count: number): string {
  const prefix = " ".repeat(count);
  return text
    .split("\n")
    .map((line) => (line.trim() ? prefix + line : line))
    .join("\n");
}

function renderRules(rules: Rule[], width: number): string[] {
  return rules.flatMap((rule) => {
    const { text, rules: children = [] } = typeof rule === "string" ? { text: rule } : rule;
    return [indentText(`- ${text}`, width), ...renderRules(children, width + 2)];
  });
}

function renderSteps(steps: Step[], depth = 0): string {
  const prefix = " ".repeat(INDENT_WIDTH * depth);
  const lines: string[] = [];
  steps.forEach((step, index) => {
    lines.push(`${prefix}${index + 1}. ${step.title}`);
    lines.push(...renderRules(step.rules ?? [], INDENT_WIDTH * (depth + 1)));
    for (const block of step.blocks ?? []) {
      lines.push("", indentText(block.replace(/\n+$/, ""), INDENT_WIDTH * (depth + 1)));
    }
    if (step.children?.length) lines.push(renderSteps(step.children, depth + 1));
  });
  return lines.join("\n");
}

// nextCommand は省略できない。最後のスクリプトは null を渡し、完了の報告を最後のステップに書く。
export function renderInstruction(intro: string, steps: Step[], nextCommand: string | null): string {
  const all = nextCommand === null
    ? steps
    : [...steps, { title: "次のスクリプトを実行する", rules: [`\`${nextCommand}\` を実行し、その標準出力の指示に従う`] }];
  return `${intro}\n\n${renderSteps(all)}`;
}
