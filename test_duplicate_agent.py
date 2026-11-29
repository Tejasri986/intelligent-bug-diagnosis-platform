from collections import Counter

from src.services.historical_retriever import _get_collection
from src.agents.duplicate_detection_agent import detect_duplicates

result = detect_duplicates(
    "TEST-1",
    "Firefox default open and save directory is not smart"
)
print(result.model_dump_json(indent=2))