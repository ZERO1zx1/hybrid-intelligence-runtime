# Root cause analysis

| Finding | Observed cause or strongest supported interpretation | Repair or decision |
|---|---|---|
| Canonical pytest initially failed collection | V10.2 shipped test_adaptive.py without its dataset.py import | Recovered the exact preceding implementation from V10.1 and reran tests. |
| Concurrent initial SQLite writers intermittently failed | Simultaneous connections unconditionally attempted to change journal mode before migration, producing database-is-locked | Only transition if needed, retry the transition within a bound, then recheck schema version under the write lock. Test concurrent first use and backup integrity. |
| First 1.7B live smoke returned a conversational answer | The test assumed unconstrained language instruction following could serve as a protocol readiness check | Keep the incorrect output as evidence. Test readiness through health and separately prove constrained JSON, exact shape and behavior. Unconstrained worker remains experimental. |
| Historical LoRA scored 12/50, behind 39/50 RAG | Three supervised examples and the observed 32–165 class train count range do not give broad 77-class exposure. This is evidence of an undersized smoke experiment, not proof of the sole cause. Training and evaluation formats differ, and PEFT/GGUF only agreed on 5/10 probe answers. | Reproduce the smoke exactly for feasibility. Use a discriminative experiment to test the task formulation. Defer causal ablations for optimizer settings, rank, tokenization and quantization. |
| Real graphical browser test blocked | Chromium launcher exists but the engine file was absent in this executor | Exercise HTTP plus dashboard JavaScript against the live server in Node. Leave browser layout, keyboard UX and accessibility audit open. |
| Missing directive sections | The message contains the ending marker but jumps from a truncated Section 16 to Section 36 | Do not infer 17–35 or declare full completion. |

HIR follow-up:

- The configured Chromium wrapper had no executable, and the Playwright CDN was denied. An independently fetched npm-packaged Chromium executed with the Chromium sandbox enabled. Real DOM, keyboard, mobile width and cancellation probes then passed.
- Adding SSE made the original fixed dependency-check fixture stale. Its expected set was updated explicitly to include futures-util, then the full Work MCP audit was rerun.
- A receipt-table rowid can be reused after high-water deletion. Schema v2 moves monotonic cursor allocation to a singleton row in the same transaction as insert. A retention-then-reinsert test verifies cursor progression.
- Scheduling by fixed priority permitted starvation. A bounded bypass counter preserves FIFO ties and moves a waiting job ahead when it has been overtaken four times; the Rust test exercises that limit.
