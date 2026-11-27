# Hybrid Intelligence Runtime 0.1.0

**Төлөв — үргэлжлүүлсэн инженерийн хүргэлт. Эцсийн release gate нээлттэй.**

Өмнөх source, evidence болон acceptance matrix-ийг тулгаж, 13 хэсгийн checksum
баталгаажуулсан. 147 шаардлагын анхны ID, үг хэллэг, өмнөх 74 PASS болон
2 UNOBSERVABLE мөрийг хадгалсан. Энэ удаагийн дүн **83 PASS, 62 PARTIAL,
0 NOT_TESTED, 2 UNOBSERVABLE**. Тайлангийн хүснэгт болон evidence архивт
шаардлага бүрийн үлдсэн ажил, шалгалтын команд, үр дүн бий.

## Хийсэн өөрчлөлт

- Gateway-ийн SQLite journal нь task төлөв, үйл явдлыг нэг transaction-д
  хадгална. SIGKILL дараа дууссан task хэвээр үлдэж, ажиллаж байсан task
  interrupted болсон. SSE нь reconnect cursor-аас нөхөж дамжуулсан.
- Journal-ийн ажиллагааны үеийн backup, шинэ файл руу restore, integrity
  check, cursor export болон гэмтсэн snapshot-ийг татгалзах шалгалтыг хийсэн.
  Receipt DB-ийн өмнөх migration, lifecycle тестүүд мөн давсан.
- Gateway зөвхөн зөвшөөрсөн loopback Host болон ижил Origin хүлээн авна.
  llama.cpp-ийн inference API нь хувийн bearer key шаарддаг. Key-гүй
  slot хүсэлт 401 буцаасан. Хоёр дахь gateway ижил journal-ийг эзэмших
  оролдлогыг татгалзсан.
- HIR Studio нь бодит task history, загварын inventory, сургалтын quality
  gate, өмнөх benchmark-ийн өгөгдлийг харуулна. Chromium дээр keyboard
  submit, cancel, history, Lab болон 390 px өргөнд overflow шалгасан.
- Qwen 1.7B ба 4B-ийн файлуудыг өмнөх manifest-ийн SHA-256-тай тулгаж,
  бодит inference, structured response, process restart болон shutdown
  шалгасан. Түүхэн LoRA-г зөвхөн тусгай туршилтын горимд ачаалж,
  base руу буцаасан. `hir model` команд нь хоёр pinned base загварын
  сонголт, атомик rollback-ийг SQLite-д хадгалж, дараагийн gateway
  асаалтаар хэрэгжүүлнэ. Experimental adapter автоматаар идэвхжихгүй.

## Хэмжилт

| Шалгалт | Ажигласан үр дүн |
|---|---|
| Rust ба Python | Rust fmt, Clippy; 3 Rust тест; 19 Python тест |
| Queue ба сэргээх | Duplicate 409, saturation 429, queued/active cancel 409; hard restart болон SSE replay амжилттай |
| Qwen3 1.7B | Startup 3.19 с, structured request 0.53 с, ~37.44 output token/с, оргил RSS ~2.01 GiB |
| Qwen3 4B | Startup 5.80 с, structured request 0.98 с, ~18.01 output token/с, оргил RSS ~4.18 GiB |
| Бодит cancellation | Хоёуланд нь HTTP 409. llama.cpp slot 1.7B-д ~998 мс, 4B-д ~1005 мс-д сул болсон |
| HF ↔ GGUF | Base болон adapter аль алинд нь prompt hash ба token ID 10/10; хариултын тохирол тус бүр 6/10 |
| Adapter quality | Өмнөх 50 жишээний gate хэвээр, хамгийн сайн untrained baseline-аас 54 пунктээр доогуур |
| README | Инженерийн эх модны 17/17 maintained directory, шаардлагатай холбоосууд хүчинтэй |
| Тусдаа задлан суулгах | Source болон public staging тус бүр build, 19 Python тест, README шалгалт давсан |
| Dependency inventory | 160 Rust, 39 core Python багц. Бүрэн CVE болон license audit нээлттэй |

Parity дээр 10 жишээ бүрийн prompt болон эх token ID-ууд таарсан. Үлдсэн
зөрүүг quantization, runtime numerics, stop нөхцөл, эсвэл conversion-ийн
аль нь үүсгэснийг тусгаарлаж баталгаажуулаагүй. Өмнөх 300-case deterministic
benchmark, classifier evaluation болон сургалтын smoke туршилтыг хадгалсан.

## Үлдсэн ажлууд

- **Инженерийн ажил.** Бүрэн model registry, атомик activation болон
  readiness-ээр баталгаажсан last-known-good, database entity lifecycle, API болон Studio-ийн үлдсэн
  лаборатори, өргөн хүрээний recovery/security, matched-precision parity,
  benchmark болон цэвэр орчноос хийсэн бүрэн end-to-end validation.
- **Гадаад зөвшөөрөл, орчны хамаарал.** Native ChatGPT Work MCP бүртгэл,
  шинэ кодын remote CI, нийтлэх зөвшөөрөл, license болон contributor
  баталгаажуулалт. Энэ ажлаас GitHub руу push хийгээгүй.
- **Ажиглах боломжгүй.** GPT billing, quota, бодит token usage болон
  дан GPT generation latency.

Public archive нь source allowlist-аар бэлдсэн **staging** багц. Production
release шаардлага нээлттэй тул package-ийн нэр, SemVer 0.1.0-г хадгалсан.
