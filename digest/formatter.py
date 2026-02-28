import re
import sys
from typing import List, Tuple


def parse_news_items(raw_text: str) -> List[Tuple[int, str]]:
    """Parse raw news text into a list of (number, text) tuples."""
    pattern = re.compile(r"(\d+)\.\s*(.*?)(?=(?:\n\d+\.)|$)", re.DOTALL)
    items: List[Tuple[int, str]] = []
    for match in pattern.finditer(raw_text.strip()):
        num = int(match.group(1))
        text = match.group(2).strip()
        score_match = re.search(r"\(Оценка:[^)]+\)$", text)
        if score_match:
            text = text[: score_match.start()].strip()
        items.append((num, text))
    return items


def format_news_items(raw_text: str) -> str:
    """Return formatted bullet list from raw news text."""
    items = parse_news_items(raw_text)
    lines = []
    for num, text in items:
        parts = [p.strip() for p in text.split("〰️") if p.strip()]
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
    parser.add_argument(
        "file", nargs="?", help="Input file. Reads from stdin if omitted"
    )
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            raw = f.read()
    else:
        raw = sys.stdin.read()

    print(format_news_items(raw))


if __name__ == "__main__":
    main()
