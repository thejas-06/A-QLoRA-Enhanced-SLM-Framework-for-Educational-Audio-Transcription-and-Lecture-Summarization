"""PDF generation for lecture summaries using fpdf2."""

import os
from datetime import datetime

from fpdf import FPDF

from config import OUTPUTS_DIR


def _ensure_output_dir() -> None:
    """Create the outputs directory if it does not exist."""
    os.makedirs(OUTPUTS_DIR, exist_ok=True)


def _generate_filename() -> str:
    """Build a timestamped PDF filename: summary_YYYY-MM-DD_HH-MM.pdf."""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    return f"summary_{timestamp}.pdf"


def _sanitize_for_pdf(text: str) -> str:
    """Replace Unicode characters with ASCII equivalents for PDF rendering."""
    # Common Unicode → ASCII replacements
    replacements = {
        "\u2022": "-",   # bullet •
        "\u2013": "-",   # en dash –
        "\u2014": "--",  # em dash —
        "\u2018": "'",   # left single quote '
        "\u2019": "'",   # right single quote '
        "\u201c": '"',   # left double quote "
        "\u201d": '"',   # right double quote "
        "\u2026": "...", # ellipsis …
        "\u2192": "->",  # right arrow →
        "\u2190": "<-",  # left arrow ←
    }
    for char, replacement in replacements.items():
        text = text.replace(char, replacement)

    # Strip emojis and any remaining non-Latin-1 characters
    cleaned = []
    for ch in text:
        try:
            ch.encode("latin-1")
            cleaned.append(ch)
        except UnicodeEncodeError:
            pass
    return "".join(cleaned)


def _parse_summary_sections(summary: str) -> list[tuple[str, str]]:
    """Split the summary into (heading, body) pairs for structured PDF layout."""
    sections: list[tuple[str, str]] = []
    current_heading = ""
    current_body_lines: list[str] = []

    for line in summary.split("\n"):
        stripped = _sanitize_for_pdf(line).strip()
        if not stripped:
            continue

        # Detect section headings by known prefixes
        is_heading = any(
            stripped.lower().startswith(prefix)
            for prefix in ["topic:", "what was taught", "terms to know",
                           "the one thing to remember"]
        )

        if is_heading:
            # Save previous section
            if current_heading or current_body_lines:
                sections.append((current_heading, "\n".join(current_body_lines)))
            current_heading = stripped
            current_body_lines = []
        else:
            current_body_lines.append(stripped)

    # Save the last section
    if current_heading or current_body_lines:
        sections.append((current_heading, "\n".join(current_body_lines)))

    return sections


class _SummaryPDF(FPDF):
    """Custom PDF with header and footer for lecture summaries."""

    def header(self) -> None:
        """Render the page header with title and session datetime."""
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 10, "Lecture Summary", new_x="LMARGIN", new_y="NEXT", align="C")
        self.set_font("Helvetica", "", 10)
        timestamp = datetime.now().strftime("%B %d, %Y  |  %I:%M %p")
        self.cell(0, 6, timestamp, new_x="LMARGIN", new_y="NEXT", align="C")
        self.ln(6)
        # Divider line
        self.set_draw_color(180, 180, 180)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(6)

    def footer(self) -> None:
        """Render page number and project name at the bottom."""
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="L")
        self.cell(0, 10, "Smart Lecture Summarization", align="R")


# Margins: left and right padding inside the A4 page
_PAGE_MARGIN = 20
_BULLET_INDENT = 8


def generate_summary_pdf(summary: str) -> str:
    """Create a formatted A4 PDF from the summary text and return the file path."""
    _ensure_output_dir()
    filename = _generate_filename()
    filepath = os.path.join(OUTPUTS_DIR, filename)
    with open(filepath, 'wb') as output:
        output.write(summary_pdf_bytes(summary))
    return filepath


def summary_pdf_bytes(summary: str) -> bytes:
    """Render directly for an HTTP download without sharing a temporary filename."""

    pdf = _SummaryPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=25)
    pdf.set_left_margin(_PAGE_MARGIN)
    pdf.set_right_margin(_PAGE_MARGIN)
    pdf.add_page()

    # Usable width after margins
    content_width = pdf.w - _PAGE_MARGIN * 2

    sections = _parse_summary_sections(summary)

    for heading, body in sections:
        if heading:
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(content_width, 9, heading)
            pdf.ln(2)

        if body:
            pdf.set_font("Helvetica", "", 11)
            for line in body.split("\n"):
                is_bullet = line.strip().startswith(("-", "*"))
                if is_bullet:
                    pdf.set_x(_PAGE_MARGIN + _BULLET_INDENT)
                    pdf.multi_cell(content_width - _BULLET_INDENT, 7, line)
                else:
                    pdf.multi_cell(content_width, 7, line)
            pdf.ln(4)

    return bytes(pdf.output())

