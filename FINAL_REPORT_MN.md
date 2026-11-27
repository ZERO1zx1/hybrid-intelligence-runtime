# HIR — PARTIAL RELEASE

HIR_COMPLETION_PLAN.zip-ийн README болон 13 хэсгийг checksum, төгсгөлийн marker-тэй нь шалгасан. Төлөвлөгөөг canonical source-д хадгалж, V11.1-ийн код, raw evidence, rejected adapter-ийг устгалгүй үргэлжлүүлсэн. Энэ нь шинэ speculative version биш.

Rust/Tokio/Axum gateway нь loopback Qwen процессыг эзэмшиж, хязгаартай queue, priority aging болон timeout ашиглана. Python MCP нь deterministic Rust/Python verifier, source-aware SQLite FTS5, optional classifier болон gateway task үйлдлүүдэд нэвтрэх зам болдог. SQLite receipt store нь operational бүртгэлээ training source-оос тусгаарлана. HIR Studio нь бодит health, RAM, queue төлөв болон inference submit/cancel үзүүлнэ.

| Гүйцэтгэсэн хэмжилт | Үр дүн |
|---|---|
| Шинэ MCP synthetic benchmark | 300/300. 270 verified, 30 зөв татгалзсан, silent error 0. Медиан 6.28 мс, P95 9.04 мс, P99 17.92 мс. |
| Жинхэнэ model cancellation | MCP цуцлалтын дараа HTTP 409, llama.cpp cancel log, 1.7B slot idle төлөв ~968 мс. Нэг non-streaming туршилт. |
| SQLite lifecycle | v1→v2 migration, transaction тасалдахад rollback, backup/restore, устгалын preview, retention, cursor export туршсан. |
| Studio browser | Sandboxed Chromium дээр render, keyboard submit, cancellation, 390 px overflow шалгасан. Удаан controlled backend ашигласан; бодит Qwen тусдаа live probe-той. |
| CPU LoRA | 3 бодит optimizer step, 13.10 с, оргил RSS 3.80 GiB. Ижил digest, exact reload. Чанарын шалгалтад унасан adapter идэвхгүй. |
| Optional classifier | 3,029 publisher holdout дээр offline accuracy 89.93%; BM25 79.20%, Jaccard 74.65%. MCP artifact 20 parity жишээ, OOD 6/6 abstain. Default унтраалттай. |

Өмнөх PEFT/GGUF 5/10 agreement нь өмнөх туршилтын нотолгоо; энэ удаа бүх parity хүчин зүйлсийг тусгаарлаж дахин хэмжээгүй. GPT quota/token/billing хэмжилт UNOBSERVABLE. Архив дахь acceptance matrix нь tested болон unresolved шаардлагыг тусад нь хадгалсан.

Нийтлэхэд бэлтгэсэн source staging-д private state, model weights, classifier NPZ, publisher dataset ороогүй. Apache-2.0 нь санал. Архив GitHub-д push, publish хийгдээгүй. Бүрэн model registry, API ба dashboard labs, security coverage, remote CI болон owner approval дутуу тул release-ийн төлөв **PARTIAL RELEASE**.

Эцсийн шалгалтаар хоёр source архивыг тусдаа задалж, тус бүр 19 Python тест, README/link шалгалтыг давсан. Rust fmt, Clippy `-D warnings`, scheduler test амжилттай. Canonical tree-ийн 17/17 maintained directory README-тэй. Acceptance matrix-ийн 147 мөрөөс 74 PASS, 66 PARTIAL, 5 NOT_TESTED, 2 UNOBSERVABLE. Production deployment эсвэл remote CI ажилласан гэж үзээгүй.
