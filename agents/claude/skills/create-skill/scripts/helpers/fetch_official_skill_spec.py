"""skills の公式仕様（Markdown）を取得して、指定したパスに保存する（generate_skill_skeleton から呼ばれる）。"""

import re
import urllib.request

DEFAULT_URL = "https://code.claude.com/docs/ja/skills.md"


def fetch_official_skill_spec(
    out_official_skills_spec_md, out_official_skills_spec_headings_md, url=DEFAULT_URL
):
    # 既定の Python の User-Agent は 403 で弾かれるため、汎用のクライアント名を付ける
    request = urllib.request.Request(
        url, headers={"User-Agent": "create-skill-spec/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    out_official_skills_spec_md.parent.mkdir(parents=True, exist_ok=True)
    out_official_skills_spec_md.write_text(text, encoding="utf-8")
    lines = text.splitlines()
    # 全文は数万トークンあるので、読む場所を決めるための見出し一覧を別ファイルに出す
    headings = []
    in_fence = False
    for i, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and re.match(r"#{1,2} ", line):
            headings.append(f"{i}: {line}")
    out_official_skills_spec_headings_md.parent.mkdir(parents=True, exist_ok=True)
    out_official_skills_spec_headings_md.write_text(
        "\n".join(headings) + "\n", encoding="utf-8"
    )
