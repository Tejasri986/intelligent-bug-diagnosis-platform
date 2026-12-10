# End-to-End Test Report

Cases run: 10 | Completed: 10 | Failed to run: 0

| ID | Bug type | Trace format | Component (exp > got) | Severity (exp > got) | Exception | Dup top % | Steps | Time (s) | Dup | Relevance |
|---|---|---|---|---|---|---|---|---|---|---|
| TC01 | Database | Python traceback | Database > Database (PASS) | High > High (PASS) | PASS | 80.6 | 7 | 0.2 | PASS | PASS |
| TC02 | Null reference | Java stack trace | User Interface > User Interface (PASS) | High > High (PASS) | PASS | 66.6 | 6 | 0.1 | PASS | PASS |
| TC03 | UI rendering | JavaScript error | User Interface > User Interface (PASS) | Medium > Medium (PASS) | PASS | 64.9 | 5 | 0.0 | PASS | PASS |
| TC04 | Authentication | C# exception | Authentication > Authentication (PASS) | High > High (PASS) | PASS | 65.0 | 7 | 0.1 | PASS | PASS |
| TC05 | File system | Go panic | File System > File System (PASS) | Medium > Medium (PASS) | PASS | 64.5 | 5 | 0.1 | PASS | PASS |
| TC06 | Performance | Plain log, no stack trace | Database > Database (PASS) | Medium > Medium (PASS) | n/a | 65.0 | 5 | 0.1 | PASS | PASS |
| TC07 | Database | Python traceback | Database > Database (PASS) | High > High (PASS) | PASS | 75.1 | 7 | 0.1 | PASS | PASS |
| TC08 | Crash | Python traceback | Unknown > Unknown (n/a) | High > High (PASS) | PASS | 59.7 | 6 | 0.1 | FAIL | PASS |
| TC09 | Network | JavaScript error | User Interface > Network (FAIL) | Medium > Medium (PASS) | n/a | 62.9 | 6 | 0.1 | PASS | PASS |
| TC10 | Edge case | Minimal report, no logs | Unknown > Unknown (n/a) | Low > Medium (FAIL) | n/a | 67.3 | 5 | 0.1 | PASS | PASS |

## Summary

- Component accuracy: 88% (7/8)
- Severity accuracy: 90% (9/10)
- Exception extraction: 100% (7/7)
- Duplicate detection quality: 90% (9/10)
- Recommendation relevance: 100% (10/10)