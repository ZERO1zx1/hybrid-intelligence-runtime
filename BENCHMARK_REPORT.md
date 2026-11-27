# Benchmark report

## Current deterministic core

The archived 210-case V10.2 workload was rerun with the canonical code. Direct B, verified MCP E, first-use cache F and repeated cache F each scored 210/210, including policy rejection tests. This is a regression comparison, not a fresh holdout.

| Path | Median local latency | Median reply bytes |
|---|---:|---:|
| Direct computation | 0.285 ms | 168 |
| Verified MCP | 6.50 ms | 244 |
| First-use cache MCP | 8.07 ms | 244 |
| Repeated cache MCP | 6.30 ms | 243 |

Warm caching's measured advantage was small and the unique-request cost was higher. Both are one-pass measurements. Cache remains optional. Replies include evidence references.

## New offline intent holdout

The publisher test split was hash sorted and the 50 previously inspected V11 items were excluded. The remaining 3,029 items were scored without model tuning on them. Word versus character representation and probability threshold were selected on dev. The retrieval report records case identifiers, source IDs, category top-k metrics, index size and timing. It does not claim document relevance ground truth.

| Method | Correct | Accuracy | Median local latency |
|---|---:|---:|---:|
| Jaccard nearest neighbor | 2,261 | 74.65% | 8.73 ms |
| SQLite FTS5 BM25 | 2,399 | 79.20% | 4.45 ms |
| Character TF-IDF logistic regression | 2,724 | 89.93% | 0.40 ms |

The classifier meets the preset offline full accuracy and improvement gates, improving on BM25 by 10.73 percentage points. With the independently dev-picked threshold, it answered 2,279/3,029 items and got 2,218 correct among those. Selective coverage is 75.24%, selective accuracy 97.32%, and the 95% Wilson lower bound is 96.58%. This does not validate an automated financial workflow. The offline candidate is not installed in the router.

The old 50-item V11 comparison between retrieval, prompt-only Qwen, RAG and LoRA has a different test set size and cannot be directly ranked against this 3,029-item run. It remains archived for the historical adapter decision. Primary GPT tokens, latency and quota effects are unobservable.

## HIR completion run

The new fixed-seed workload ran 300 synthetic cases through actual stdio MCP. All 270 expected verified responses and 30 policy rejections matched, with zero observed silent errors. Median/P95/P99 round trip was 6.28/9.04/17.92 ms. Median serialized reply was 239 bytes. No direct GPT baseline was run for these cases.

The publisher classifier evaluation was rerun from frozen train/dev/test splits. The standalone NPZ export was tested under an explicit flag and verified digest on 20 held-out rows via actual MCP, plus six non-domain sentinels. All 20 artifact decisions agreed with the offline evaluator and all six sentinels abstained. The sentinel result does not establish general OOD reliability. Default remains disabled; the model artifact is omitted from the public archive.

Real 1.7B upstream cancellation was observed for one active nonstreaming job. The gateway returned 409, llama.cpp logged cancellation, and its /slots endpoint reported idle about 968 ms from the MCP cancellation initiation. This is one observed sample rather than a cancellation SLA.
