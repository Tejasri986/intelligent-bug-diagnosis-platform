# Knowledge Base Size Test

Test cases: 10 (1 expected duplicate). Similarity uses the app's own formula (distance type: cosine). App duplicate threshold: 85.0%. Query format matched to the app: title+description.
Smaller sizes are random samples of the full knowledge base (averaged over trials).

| KB entries | Trials | Avg best-match similarity (%) | Duplicate found at app threshold (>= 85.0%) | Duplicate found at >= 70.0% | Unrelated bugs wrongly >= 70.0% |
|---|---|---|---|---|---|
| 10 | 5 | 60.3 | 0.0 / 1 | 0.0 / 1 | 0.0 / 9 |
| 20 | 5 | 62.6 | 0.0 / 1 | 0.2 / 1 | 0.2 / 9 |
| 40 | 5 | 65.4 | 0.0 / 1 | 0.6 / 1 | 0.6 / 9 |
| 62 | 1 | 67.9 | 0.0 / 1 | 1.0 / 1 | 1.0 / 9 |

## Per-case check at full size (this script vs the app's e2e run)

| Case | Expected duplicate | This script (%) | App e2e run (%) |
|---|---|---|---|
| TC01 | False | 80.1 | 80.6 |
| TC02 | False | 68.6 | 66.6 |
| TC03 | False | 65.6 | 64.9 |
| TC04 | False | 64.1 | 65.0 |
| TC05 | False | 66.2 | 64.5 |
| TC06 | False | 65.0 | 65.0 |
| TC07 | True | 78.0 | 75.1 |
| TC08 | False | 61.6 | 59.7 |
| TC09 | False | 62.7 | 62.9 |
| TC10 | False | 67.3 | 67.3 |