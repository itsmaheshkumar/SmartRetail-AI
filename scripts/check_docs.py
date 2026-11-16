"""Check published Markdown's local links without reading private data or networking.

External URLs are syntax-counted, not declared live. The actual demo URL is
verified separately; checking a Streamlit HTML shell is not a browser UI test.
"""
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def main():
    documents = [ROOT/"README.md", ROOT/"AGENTS.md"]
    documents += sorted((ROOT/"docs").rglob("*.md"))
    documents += sorted((ROOT/"powerbi").glob("*.md"))
    errors = []
    local_count = external_count = 0
    for path in documents:
        text = path.read_text(encoding="utf-8-sig")
        # Code examples may contain intentionally illustrative Markdown/paths.
        text = re.sub(r"```[^\n]*\n.*?```", "", text, flags=re.S)
        for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip()
            if target.startswith("<"):
                target = target[1:target.index(">")]
            else:
                target = target.split(' "', 1)[0]
            parts = urlsplit(target)
            if parts.scheme in ["https", "http"]:
                external_count += 1
                if not parts.netloc or any(c.isspace() for c in target):
                    errors.append(f"{path.relative_to(ROOT)}: malformed external URL")
                continue
            if parts.scheme == "mailto":
                continue
            local_count += 1
            destination = (path.parent/unquote(parts.path)).resolve()
            if parts.scheme or not destination.is_relative_to(ROOT):
                errors.append(f"{path.relative_to(ROOT)}: nonportable/outside-repository link {target}")
            elif not destination.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing target {target}")
            # Fragment identifiers and rendered Mermaid require GitHub/browser review.
    for error in errors:
        print(f"FAIL: {error}")
    print(f"Checked {len(documents)} Markdown files, {local_count} local links, {external_count} external URLs; {len(errors)} errors.")
    if not errors:
        print("PASS: local link targets exist. External availability, fragments, Mermaid and screenshot pixels require separate checks.")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
