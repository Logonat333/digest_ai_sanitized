import re
import sys
from typing import List, Tuple


def parse_news_items(raw_text: str) -> List[Tuple[int, str]]:
    """Extract numbered news items from raw text."""
    pattern = re.compile(r"^(\d+)\.\s*(.*?)(?=\n\d+\.\s|$)", re.DOTALL | re.MULTILINE)
    items: List[Tuple[int, str]] = []
    for match in pattern.finditer(raw_text.strip()):
        num = int(match.group(1))
        text = match.group(2).strip()
        score_match = re.search(r"\(Оценка:[^)]+\)$", text)
        if score_match:
            text = text[: score_match.start()].strip()
        items.append((num, text))
    return items


_KEYCAP_PATTERN = re.compile(r"[1-9]\ufe0f?\u20e3")
_SIMPLE_NUM_PATTERN = re.compile(r"(?<!\d)[1-9]\\.")


def split_subpoints(text: str) -> List[str]:
    """Split a news text into subpoints if it contains bullet markers."""
    if "〰️" in text:
        parts = [p.strip() for p in text.split("〰️") if p.strip()]
        return parts

    if _KEYCAP_PATTERN.search(text):
        parts = _KEYCAP_PATTERN.split(text)
        return [p.strip(" .:-") for p in parts if p.strip()]

    if _SIMPLE_NUM_PATTERN.search(text):
        parts = _SIMPLE_NUM_PATTERN.split(text)
        return [p.strip(" .:-") for p in parts if p.strip()]

    return [text.strip()]


def format_news_items(raw_text: str) -> str:
    """Format raw news text into a numbered list with bullet subpoints."""
    items = parse_news_items(raw_text)
    lines: List[str] = []
    for num, text in items:
        parts = split_subpoints(text)
        if not parts:
            continue
        header = parts[0]
        lines.append(f"{num}. {header}")
        for bullet in parts[1:]:
            lines.append(f"   - {bullet}")
        lines.append("")
    return "\n".join(lines).strip()


def main(argv: List[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Format raw digest text")
    parser.add_argument("file", nargs="?", help="Input file or stdin")
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            raw = f.read()
    else:
        raw = sys.stdin.read()

    print(format_news_items(raw))


if __name__ == "__main__":
    main()
