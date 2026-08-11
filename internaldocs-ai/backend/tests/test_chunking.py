from app.services.chunking import chunk_text


def test_empty_text_produces_no_chunks():
    assert chunk_text("", chunk_size_words=10, overlap_words=2) == []


def test_short_text_produces_a_single_chunk():
    text = "one two three"
    assert chunk_text(text, chunk_size_words=10, overlap_words=2) == ["one two three"]


def test_long_text_splits_with_overlap():
    words = [f"w{i}" for i in range(25)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size_words=10, overlap_words=3)

    assert len(chunks) > 1
    # the last 3 words of each chunk should reappear as the first 3 words of
    # the next chunk — that's the overlap doing its job.
    for first, second in zip(chunks, chunks[1:]):
        assert first.split()[-3:] == second.split()[:3]


def test_trailing_words_are_not_dropped():
    words = [f"w{i}" for i in range(12)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size_words=10, overlap_words=2)
    all_words = " ".join(chunks).split()
    assert "w11" in all_words


def test_zero_overlap_produces_non_overlapping_chunks():
    words = [f"w{i}" for i in range(20)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size_words=10, overlap_words=0)
    assert chunks == [" ".join(words[0:10]), " ".join(words[10:20])]
