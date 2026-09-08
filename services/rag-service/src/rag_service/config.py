import os
from dotenv import load_dotenv

load_dotenv()

ICICLE_EMBEDDING_URL = os.getenv(
    "ICICLE_EMBEDDING_URL",
    "http://localhost:8010/v1/embed",
)

ICICLE_VECTOR_DB_URL = os.getenv(
    "ICICLE_VECTOR_DB_URL",
    "http://localhost:8011",
)

TAPIS_JWT = os.getenv("TAPIS_JWT", "")

# Tokenizer we use locally to count tokens for chunking accurately.
# We do NOT run the embedding model — that runs on ICICLE.
EMBEDDING_MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL_NAME",
    "Qwen/Qwen3-Embedding-0.6B",
)

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "512"))       # target tokens per chunk
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "64"))  # tokens overlap between chunks

DEFAULT_COLLECTION = os.getenv("DEFAULT_COLLECTION", "agriculture")

# How many chunks to retrieve per query
TOP_K = int(os.getenv("TOP_K", "8"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.5"))