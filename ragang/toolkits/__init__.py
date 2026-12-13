"""Optional Ragas and RAGChecker metrics for native and observed RAG runs."""

import os

# Ragas sends usage analytics to its developers by default. RAGANG evaluates private, on-premise
# data, so analytics stay off before any Ragas module is imported.
os.environ["RAGAS_DO_NOT_TRACK"] = "true"
