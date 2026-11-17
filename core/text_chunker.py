"""Split transcript text into overlapping word-based chunks."""

from config import CHUNK_SIZE_WORDS, CHUNK_OVERLAP_WORDS


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE_WORDS,
    overlap: int = CHUNK_OVERLAP_WORDS,
) -> list[str]:
    """Split text into chunks of `chunk_size` words with `overlap` word overlap."""
    words = text.split()

    if len(words) <= chunk_size:
        return [text]

    step = chunk_size - overlap
    chunks: list[str] = []

    for start in range(0, len(words), step):
        chunk_words = words[start : start + chunk_size]
        chunks.append(" ".join(chunk_words))

        # Stop once we've included the last word
        if start + chunk_size >= len(words):
            break

    return chunks
