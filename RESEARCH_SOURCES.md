# Primary sources

- [SQLite FTS5](https://sqlite.org/fts5.html). Literal-term FTS queries and BM25 rank. SQLite version was read in the shipped environment.
- [SQLite WAL](https://sqlite.org/wal.html). Journal mode persists and can contend during initialization. The migration regression specifically exercises simultaneous first use.
- [scikit-learn text feature extraction](https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction). Sparse word and character n-grams.
- [scikit-learn logistic regression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html). Offline discriminative baseline.
- [PolyAI BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data). Publisher text, intent labels and official test split. See training/provenance.json.
- [llama.cpp pinned source](https://github.com/ggml-org/llama.cpp/tree/a07831a0081f00077b3cf676514c45e34167126c). Verified build used by the local runtime.
- [OpenAI Usage Policies](https://openai.com/policies/usage-policies/). Effective November 20, 2026. Training consumes only publisher material, and the report remains operational evidence.

- [Axum 0.8.9 SSE](https://docs.rs/axum/0.8.9/axum/response/sse/). Verified bounded, reconnectable snapshot transport.
- [SQLite online backup](https://sqlite.org/backup.html). Source for backend snapshot semantics; restoration publishes a new path rather than replacing an active DB.
