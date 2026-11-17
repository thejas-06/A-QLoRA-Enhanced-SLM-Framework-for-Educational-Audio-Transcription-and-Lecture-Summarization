"""Normalize study-guide layout without changing its claims."""
import re


def format_summary(text: str) -> str:
    """Make emoji headings and bullet characters render as separate Markdown blocks."""
    text = text.replace("\r\n", "\n")
    for heading in ("📌 Topic:", "🔑 What Was Taught Today:", "📝 Terms to Know:",
                    "⚡ The One Thing to Remember:"):
        text = text.replace(heading, "\n\n" + heading)
    text = re.sub(r"[ \t]*•[ \t]*", "\n- ", text)
    text = re.sub(r"(?m)^([^\n]*:)\n(?=- )", r"\1\n\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
