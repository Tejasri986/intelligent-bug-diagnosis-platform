import sys
from src.services.kb_growth import add_resolved_bug, get_kb_stats, SUBMISSIONS_DIR

if len(sys.argv) < 3:
    print('Usage: python test_kb_growth.py <report_id_prefix> "<confirmed fix>"')
    sys.exit(1)

prefix, fix = sys.argv[1], sys.argv[2]
matches = list(SUBMISSIONS_DIR.glob(f"{prefix}*.json"))
if len(matches) != 1:
    print(f"Expected exactly 1 match for '{prefix}', found {len(matches)}")
    sys.exit(1)

report_id = matches[0].stem
print("Before:", get_kb_stats())
print(add_resolved_bug(report_id, fix))
print("After: ", get_kb_stats())