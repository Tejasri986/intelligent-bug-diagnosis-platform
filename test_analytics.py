import json
from src.services.pattern_analytics import analyze_patterns

print(json.dumps(analyze_patterns(), indent=2))