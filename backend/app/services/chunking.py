def chunk_text(text: str, chunk_size_words: int, overlap_words: int) -> list[str]:
    """Splits text into overlapping, fixed-size word chunks.

    Word count is a simple proxy for token count (~1 word ≈ 1.3 tokens for
    English), good enough for a first version. Overlap prevents a sentence
    that straddles a chunk boundary from having its meaning lost to either
    chunk alone.
    """
    words = text.split()
    if not words:
        return []

    step = max(chunk_size_words - overlap_words, 1)
    chunks: list[str] = []
    for start in range(0, len(words), step):
        piece = words[start : start + chunk_size_words]
        if not piece:
            break
        chunks.append(" ".join(piece))
        if start + chunk_size_words >= len(words):
            break
    return chunks
