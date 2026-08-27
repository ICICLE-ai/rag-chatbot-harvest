import re
from typing import List

from transformers import AutoTokenizer

from . import config
# Load the Qwen3-Embedding tokenizer once at import time.
# We only use it to COUNT tokens accurately — we do NOT run the
# embedding model locally. The actual embedding happens on ICICLE.
_tokenizer = AutoTokenizer.from_pretrained(config.EMBEDDING_MODEL_NAME)

def count_tokens(text: str) -> int:
    #Return the exact token count for a piece of text.
    return len(_tokenizer.encode(text, add_special_tokens=False))

# Regex to split text on sentence-ending punctuation followed by whitespace
# and a capital letter/number. Not perfect for edge cases (abbreviations
# like "Dr.", decimals like "3.14") but good enough for the vast majority
# of English prose in agricultural publications.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def _split_into_sentences(text: str) -> List[str]:
    """Break a piece of text into a list of sentences."""
    sentences = _SENTENCE_SPLIT_RE.split(text.strip())
    return [s.strip() for s in sentences if s.strip()]

def chunk_text(
    text: str,
    chunk_size: int = None,
    overlap: int = None,
) -> List[str]:
    """
    Split text into ~chunk_size-token chunks, snapped to sentence
    boundaries. Consecutive chunks share `overlap` tokens of context.

    Returns a list of chunk strings.
    """
    # Use config defaults if caller didn't pass explicit values
    if chunk_size is None:
        chunk_size = config.CHUNK_SIZE
    if overlap is None:
        overlap = config.CHUNK_OVERLAP

    sentences = _split_into_sentences(text)
    if not sentences:
        return []

    chunks = []
    current_sentences = []
    current_tokens = 0

    for sentence in sentences:
        sentence_tokens = count_tokens(sentence)

        # If adding this sentence would push us over chunk_size,
        # save the current chunk and start a new one.
        if current_tokens + sentence_tokens > chunk_size and current_sentences:
            chunks.append(" ".join(current_sentences))
            # Start the next chunk with some overlap for context continuity
            current_sentences, current_tokens = _make_overlap(
                current_sentences, overlap
            )

        current_sentences.append(sentence)
        current_tokens += sentence_tokens

    # Emit anything left over at the end
    if current_sentences:
        chunks.append(" ".join(current_sentences))

    return chunks
def _make_overlap(sentences: List[str], target_overlap: int):
    """
    Take the last few sentences of a completed chunk, enough to add up
    to about `target_overlap` tokens. These sentences seed the start of
    the next chunk so ideas aren't cut across boundaries.

    Returns (overlap_sentences, overlap_token_count).
    """
    overlap_sentences = []
    overlap_tokens = 0

    # Walk sentences from the end, adding until we hit target_overlap
    for sentence in reversed(sentences):
        t = count_tokens(sentence)
        if overlap_tokens + t > target_overlap and overlap_sentences:
            break
        overlap_sentences.insert(0, sentence)
        overlap_tokens += t

    return overlap_sentences, overlap_tokens