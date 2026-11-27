mod catalog;
mod journal;
mod scheduler;
use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, Path as RoutePath, Request, State},
    http::{HeaderMap, StatusCode},
    middleware::{self, Next},
    response::{
        Html, IntoResponse, Response,
        sse::{Event, KeepAlive, Sse},
    },
    routing::{get, post},
};
use clap::Parser;
use scheduler::Scheduler;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{io::Read, path::PathBuf, sync::Arc, time::Duration};
use sysinfo::System;
use tokio::{process::Command, time::timeout};
use tracing::info;

#[derive(Parser)]
struct Args {
    #[arg(long, default_value_t = 18094)]
    port: u16,
    #[arg(long, default_value_t = 18095)]
    backend_port: u16,
    #[arg(long, default_value = ".v102-state/gateway.sqlite3")]
    task_journal: PathBuf,
    #[arg(long)]
    backend_key_file: Option<PathBuf>,
    #[arg(long)]
    cache: bool,
    #[arg(long)]
    binary: PathBuf,
    #[arg(long)]
    lora: Option<PathBuf>,
    #[arg(long, requires = "lora")]
    experimental_adapter: bool,
    #[arg(long, default_value_t = 1, value_parser = clap::value_parser!(u16).range(0..=3))]
    restart_limit: u16,
    #[arg(long, default_value_t = 40000, value_parser = clap::value_parser!(u64).range(100..=45000))]
    timeout_ms: u64,
    #[arg(long, default_value_t = 8, value_parser = clap::value_parser!(u16).range(0..=64))]
    max_waiting: u16,
    #[arg(long)]
    model: PathBuf,
    #[arg(long, default_value_t = 8, value_parser = clap::value_parser!(u16).range(1..=8))]
    threads: u16,
    #[arg(long, default_value_t = 2048, value_parser = clap::value_parser!(u16).range(1024..=8192))]
    context: u16,
}

#[derive(Serialize)]
struct PublicConfig {
    max_waiting: u16,
    request_timeout_ms: u64,
    context: u16,
    threads: u16,
    restart_limit: u16,
    prompt_cache_enabled: bool,
    experimental_adapter_enabled: bool,
}

struct Gateway {
    client: reqwest::Client,
    scheduler: Arc<Scheduler>,
    request_timeout: Duration,
    event_slots: Arc<tokio::sync::Semaphore>,
    catalog: catalog::ModelCatalog,
    config: PublicConfig,
    backend: String,
    port: u16,
    journal_directory: PathBuf,
}

#[derive(Deserialize, Serialize)]
struct Message {
    role: String,
    content: String,
}

#[derive(Deserialize, Serialize)]
struct Completion {
    messages: Vec<Message>,
    max_tokens: u16,
    temperature: f32,
    chat_template_kwargs: Value,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    response_format: Option<Value>,
}

async fn enforce_loopback(
    State(state): State<Arc<Gateway>>,
    request: Request,
    next: Next,
) -> Response {
    let authority = request
        .headers()
        .get("host")
        .and_then(|value| value.to_str().ok());
    let allowed = [
        format!("127.0.0.1:{}", state.port),
        format!("localhost:{}", state.port),
    ];
    let valid_host = authority.is_some_and(|host| allowed.iter().any(|value| value == host));
    let valid_origin = request.headers().get("origin").is_none_or(|origin| {
        origin.to_str().is_ok_and(|origin| {
            origin
                .strip_prefix("http://")
                .is_some_and(|host| Some(host) == authority)
        })
    });
    let response = if valid_host && valid_origin {
        next.run(request).await
    } else {
        StatusCode::FORBIDDEN.into_response()
    };
    let status = response.status();
    let mut response = if (status.is_client_error() || status.is_server_error())
        && !response
            .headers()
            .get("content-type")
            .is_some_and(|value| value.as_bytes().starts_with(b"application/json"))
    {
        (status, Json(serde_json::json!({"error": {
            "status": status.as_u16(), "message": status.canonical_reason().unwrap_or("Request failed")
        }}))).into_response()
    } else {
        response
    };
    response.headers_mut().insert(
        "x-content-type-options",
        axum::http::HeaderValue::from_static("nosniff"),
    );
    response.headers_mut().insert(
        "cache-control",
        axum::http::HeaderValue::from_static("no-store"),
    );
    response
}

async fn health(State(state): State<Arc<Gateway>>) -> (StatusCode, Json<Value>) {
    let ready = state
        .client
        .get(format!("{}/health", state.backend))
        .timeout(Duration::from_secs(2))
        .send()
        .await
        .is_ok_and(|response| response.status().is_success());
    let mut system = System::new();
    system.refresh_memory();
    (
        if ready {
            StatusCode::OK
        } else {
            StatusCode::SERVICE_UNAVAILABLE
        },
        Json(
            serde_json::json!({"ready":ready,"available_memory_bytes":system.available_memory(),"model":state.catalog.active()}),
        ),
    )
}

async fn events(
    State(state): State<Arc<Gateway>>,
    headers: HeaderMap,
) -> Result<
    Sse<impl futures_util::Stream<Item = Result<Event, std::convert::Infallible>>>,
    StatusCode,
> {
    let requested = headers
        .get("last-event-id")
        .map(|value| {
            value
                .to_str()
                .ok()
                .and_then(|v| v.parse::<i64>().ok())
                .filter(|&v| v >= 0)
                .ok_or(StatusCode::BAD_REQUEST)
        })
        .transpose()?;
    let (first, last) = state.scheduler.cursor_bounds()?;
    let cursor = requested.unwrap_or(last);
    let slot = state
        .event_slots
        .clone()
        .try_acquire_owned()
        .map_err(|_| StatusCode::TOO_MANY_REQUESTS)?;
    let mut changed = state.scheduler.subscribe();
    changed.mark_changed();
    let reset = cursor > last || cursor < first.saturating_sub(1);
    let initial = requested.is_none();
    let stream = futures_util::stream::unfold(
        (state, changed, slot, cursor, reset, initial),
        |(state, mut changed, slot, mut cursor, mut reset, initial)| async move {
            let event = if initial {
                Event::default()
                    .event("snapshot")
                    .id(cursor.to_string())
                    .data(snapshot(&state).to_string())
            } else {
                match state.scheduler.cursor_bounds() {
                    Ok((first, last))
                        if reset || cursor > last || cursor < first.saturating_sub(1) =>
                    {
                        cursor = last;
                        reset = false;
                        Event::default()
                            .event("reset")
                            .id(last.to_string())
                            .data(snapshot(&state).to_string())
                    }
                    Ok(_) => match state.scheduler.events(cursor, 1) {
                        Ok(events) => match events.into_iter().next() {
                            Some(task) => {
                                cursor = task.sequence;
                                Event::default()
                                    .event("task")
                                    .id(cursor.to_string())
                                    .data(serde_json::to_string(&task).expect("serializable event"))
                            }
                            None => {
                                tokio::select! {
                                    _ = changed.changed() => {},
                                    _ = tokio::time::sleep(Duration::from_secs(2)) => {},
                                }
                                Event::default()
                                    .event("snapshot")
                                    .data(snapshot(&state).to_string())
                            }
                        },
                        Err(_) => return None,
                    },
                    Err(_) => return None,
                }
            };
            Some((Ok(event), (state, changed, slot, cursor, reset, false)))
        },
    );
    Ok(Sse::new(stream).keep_alive(KeepAlive::default()))
}

fn snapshot(state: &Gateway) -> Value {
    let (active, queued) = state.scheduler.counts();
    let mut system = System::new();
    system.refresh_memory();
    let disks = sysinfo::Disks::new_with_refreshed_list();
    let available_disk = disks
        .iter()
        .filter(|disk| state.journal_directory.starts_with(disk.mount_point()))
        .max_by_key(|disk| disk.mount_point().components().count())
        .map(|disk| disk.available_space());
    serde_json::json!({"active":active,"queued":queued,"model":state.catalog.active(),
        "available_memory_bytes":system.available_memory(), "total_memory_bytes":system.total_memory(),
        "journal_disk_available_bytes":available_disk,
        "logical_cpu_count":std::thread::available_parallelism().ok().map(usize::from)})
}

#[derive(Deserialize)]
struct EventPage {
    #[serde(default)]
    after: i64,
    limit: Option<u16>,
    #[serde(default)]
    tail: bool,
}

async fn task_events(
    State(state): State<Arc<Gateway>>,
    axum::extract::Query(query): axum::extract::Query<EventPage>,
) -> Result<Json<Value>, StatusCode> {
    let limit = query.limit.unwrap_or(50);
    if query.after < 0 || !(1..=100).contains(&limit) {
        return Err(StatusCode::BAD_REQUEST);
    }
    let (oldest, latest) = state.scheduler.cursor_bounds()?;
    let after = if query.tail {
        latest.saturating_sub(i64::from(limit))
    } else {
        query.after
    };
    let events = state.scheduler.events(after, limit)?;
    let next = events.last().map_or(after, |event| event.sequence);
    Ok(Json(
        serde_json::json!({"events": events, "next": next, "oldest": oldest, "latest": latest}),
    ))
}

async fn completion(
    State(state): State<Arc<Gateway>>,
    headers: HeaderMap,
    Json(body): Json<Completion>,
) -> Result<Json<Value>, StatusCode> {
    if body.messages.is_empty()
        || body.messages.len() > 4
        || body.max_tokens == 0
        || body.max_tokens > 256
        || body
            .messages
            .iter()
            .any(|m| m.content.len() > 12000 || !matches!(m.role.as_str(), "system" | "user"))
        || !(0.0..=1.0).contains(&body.temperature)
    {
        return Err(StatusCode::BAD_REQUEST);
    }
    let request_id = headers
        .get("x-task-id")
        .map(|value| value.to_str())
        .transpose()
        .map_err(|_| StatusCode::BAD_REQUEST)?;
    let priority = headers
        .get("x-task-priority")
        .map(|value| {
            value
                .to_str()
                .ok()
                .and_then(|value| value.parse::<u8>().ok())
                .filter(|p| *p <= 2)
                .ok_or(StatusCode::BAD_REQUEST)
        })
        .transpose()?
        .unwrap_or(1);
    let mut ticket = state.scheduler.admit(request_id, priority)?;
    let outcome = timeout(state.request_timeout, async {
        ticket.ready().await?;
        tokio::select! {
            biased;
            _ = ticket.cancelled() => Err(StatusCode::CONFLICT),
            result = forward(&state, &body) => result,
        }
    })
    .await
    .unwrap_or(Err(StatusCode::GATEWAY_TIMEOUT));
    ticket.finish(match &outcome {
        Ok(_) => "completed",
        Err(code) if *code == StatusCode::GATEWAY_TIMEOUT => "timed_out",
        Err(_) => "failed",
    })?;
    let mut outcome = outcome?;
    outcome
        .as_object_mut()
        .ok_or(StatusCode::BAD_GATEWAY)?
        .insert("task_id".into(), Value::String(ticket.id().to_owned()));
    Ok(Json(outcome))
}

async fn task_status(
    State(state): State<Arc<Gateway>>,
    RoutePath(id): RoutePath<String>,
) -> Result<Json<Value>, StatusCode> {
    let status = state
        .scheduler
        .durable_status(&id)?
        .ok_or(StatusCode::NOT_FOUND)?;
    Ok(Json(serde_json::json!({"task_id":id,"status":status})))
}

async fn cancel_task(
    State(state): State<Arc<Gateway>>,
    RoutePath(id): RoutePath<String>,
) -> StatusCode {
    match state.scheduler.cancel(&id) {
        Ok(true) => StatusCode::ACCEPTED,
        Ok(false) => StatusCode::NOT_FOUND,
        Err(status) => status,
    }
}

async fn forward(state: &Gateway, body: &Completion) -> Result<Value, StatusCode> {
    let mut system = System::new();
    system.refresh_memory();
    if system.available_memory() < 768 * 1024 * 1024 {
        return Err(StatusCode::SERVICE_UNAVAILABLE);
    }
    let payload = serde_json::to_vec(&body).map_err(|_| StatusCode::BAD_REQUEST)?;
    let mut response = state
        .client
        .post(format!("{}/v1/chat/completions", state.backend))
        .header("content-type", "application/json")
        .body(payload)
        .send()
        .await
        .map_err(|err| {
            if err.is_timeout() {
                StatusCode::GATEWAY_TIMEOUT
            } else {
                StatusCode::BAD_GATEWAY
            }
        })?;
    if !response.status().is_success() {
        return Err(if response.status().is_client_error() {
            StatusCode::UNPROCESSABLE_ENTITY
        } else {
            StatusCode::BAD_GATEWAY
        });
    }
    let mut bytes = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(|err| {
        if err.is_timeout() {
            StatusCode::GATEWAY_TIMEOUT
        } else {
            StatusCode::BAD_GATEWAY
        }
    })? {
        if bytes.len() + chunk.len() > 65536 {
            return Err(StatusCode::BAD_GATEWAY);
        }
        bytes.extend_from_slice(&chunk);
    }
    let mut value: Value = serde_json::from_slice(&bytes).map_err(|_| StatusCode::BAD_GATEWAY)?;
    let object = value.as_object_mut().ok_or(StatusCode::BAD_GATEWAY)?;
    object.insert(
        "worker_model".into(),
        Value::String(state.catalog.active().to_owned()),
    );
    Ok(value)
}

fn launch(
    args: &Args,
    backend_key: &str,
) -> Result<tokio::process::Child, Box<dyn std::error::Error + Send + Sync>> {
    let mut system = System::new();
    system.refresh_memory();
    if system.available_memory() < args.model.metadata()?.len() + 1024 * 1024 * 1024 {
        return Err("insufficient observed memory headroom".into());
    }
    let mut command = Command::new(&args.binary);
    #[cfg(target_os = "linux")]
    {
        let gateway_pid = std::process::id();
        // The forked child performs only system calls before exec.
        unsafe {
            command.pre_exec(move || {
                if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL, 0, 0, 0) != 0 {
                    return Err(std::io::Error::last_os_error());
                }
                if libc::getppid() as u32 != gateway_pid {
                    return Err(std::io::Error::from_raw_os_error(libc::ESRCH));
                }
                Ok(())
            });
        }
    }
    command
        .env("LLAMA_API_KEY", backend_key)
        .arg("-m")
        .arg(&args.model);
    if let Some(ref lora) = args.lora {
        if !lora.is_file() {
            return Err("adapter is not a regular file".into());
        }
        command.arg("--lora").arg(lora);
    }
    let child = command
        .args([
            "-ngl",
            "0",
            "-c",
            &args.context.to_string(),
            "-t",
            &args.threads.to_string(),
            "-tb",
            &args.threads.to_string(),
            "-np",
            "1",
            "--host",
            "127.0.0.1",
            "--port",
            &args.backend_port.to_string(),
            "--jinja",
            if args.cache {
                "--cache-prompt"
            } else {
                "--no-cache-prompt"
            },
        ])
        .kill_on_drop(true)
        .spawn()?;
    info!(pid=?child.id(), "started inference child");
    Ok(child)
}

async fn shutdown_signal() -> std::io::Result<()> {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{SignalKind, signal};
        let mut terminate = signal(SignalKind::terminate())?;
        tokio::select! {
            result = tokio::signal::ctrl_c() => result,
            _ = terminate.recv() => Ok(()),
        }
    }
    #[cfg(not(unix))]
    tokio::signal::ctrl_c().await
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    tracing_subscriber::fmt().init();
    let args = Args::parse();
    if args.lora.is_some() && !args.experimental_adapter {
        return Err(
            "adapter is not approved for default activation; use explicit experiment mode".into(),
        );
    }
    if args.port == args.backend_port {
        return Err("gateway and inference ports must differ".into());
    }
    let listener = tokio::net::TcpListener::bind(("127.0.0.1", args.port)).await?;
    let catalog = catalog::ModelCatalog::inspect(&args.model)?;
    let backend_guard = std::net::TcpListener::bind(("127.0.0.1", args.backend_port))?;
    drop(backend_guard);
    if let Some(parent) = args
        .task_journal
        .parent()
        .filter(|path| !path.as_os_str().is_empty())
    {
        use std::os::unix::fs::DirBuilderExt;
        std::fs::DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(parent)?;
    }
    let journal = journal::Journal::open(&args.task_journal)?;
    let backend_key = match &args.backend_key_file {
        Some(path) => {
            use std::os::unix::fs::PermissionsExt;
            let file = std::fs::File::open(path)?;
            let metadata = file.metadata()?;
            if !metadata.is_file()
                || metadata.permissions().mode() & 0o077 != 0
                || metadata.len() > 129
            {
                return Err("backend key file must be private and contain one key".into());
            }
            let mut key = String::new();
            file.take(130).read_to_string(&mut key)?;
            let key = key.trim();
            if !(32..=128).contains(&key.len()) || !key.bytes().all(|b| b.is_ascii_alphanumeric()) {
                return Err("backend key must be 32–128 ASCII letters or digits".into());
            }
            key.to_owned()
        }
        None => {
            let mut bytes = [0u8; 32];
            std::fs::File::open("/dev/urandom")?.read_exact(&mut bytes)?;
            bytes.iter().map(|byte| format!("{byte:02x}")).collect()
        }
    };
    let mut authorization =
        reqwest::header::HeaderValue::from_str(&format!("Bearer {backend_key}"))?;
    authorization.set_sensitive(true);
    let mut backend_headers = reqwest::header::HeaderMap::new();
    backend_headers.insert(reqwest::header::AUTHORIZATION, authorization);
    let mut child = launch(&args, &backend_key)?;
    let state = Arc::new(Gateway {
        client: reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .default_headers(backend_headers)
            .timeout(Duration::from_millis(args.timeout_ms))
            .build()?,
        scheduler: Scheduler::new(usize::from(args.max_waiting), journal),
        event_slots: Arc::new(tokio::sync::Semaphore::new(16)),
        request_timeout: Duration::from_millis(args.timeout_ms),
        catalog,
        config: PublicConfig {
            max_waiting: args.max_waiting,
            request_timeout_ms: args.timeout_ms,
            context: args.context,
            threads: args.threads,
            restart_limit: args.restart_limit,
            prompt_cache_enabled: args.cache,
            experimental_adapter_enabled: args.experimental_adapter,
        },
        port: args.port,
        journal_directory: args.task_journal.canonicalize()?,
        backend: format!("http://127.0.0.1:{}", args.backend_port),
    });
    let app = Router::new()
        .route(
            "/",
            get(|| async { Html(include_str!("../dashboard.html")) }),
        )
        .route("/health", get(health))
        .route("/ready", get(health))
        .route(
            "/config",
            get(|State(state): State<Arc<Gateway>>| async move {
                Json(serde_json::to_value(&state.config).expect("serializable configuration"))
            }),
        )
        .route(
            "/models",
            get(|State(state): State<Arc<Gateway>>| async move { Json(state.catalog.snapshot()) }),
        )
        .route(
            "/training/gate",
            get(|| async { Json(catalog::training_gate()) }),
        )
        .route(
            "/benchmarks/summary",
            get(|| async { Json(catalog::benchmark_summary()) }),
        )
        .route(
            "/metrics",
            get(|State(state): State<Arc<Gateway>>| async move { Json(snapshot(&state)) }),
        )
        .route("/events", get(events))
        .route("/tasks/events", get(task_events))
        .route("/tasks/{id}", get(task_status).delete(cancel_task))
        .route("/v1/chat/completions", post(completion))
        .layer(DefaultBodyLimit::max(32768))
        .layer(middleware::from_fn_with_state(
            state.clone(),
            enforce_loopback,
        ))
        .with_state(state);
    let serve = async { axum::serve(listener, app).await };
    tokio::pin!(serve);
    let stop = shutdown_signal();
    tokio::pin!(stop);
    let mut restarts = 0;
    loop {
        tokio::select! {
            status = child.wait() => {
                let status = status?;
                if restarts >= args.restart_limit {
                    return Err(format!("inference child exited: {status}").into());
                }
                restarts += 1;
                info!(%status, restarts, "retrying crashed inference child");
                tokio::select! {
                    _ = tokio::time::sleep(Duration::from_millis(400)) => {},
                    result = &mut stop => { result?; return Ok(()); }
                    result = &mut serve => { result?; return Ok(()); }
                }
                child = launch(&args, &backend_key)?;
            }
            result = &mut serve => { result?; break; }
            result = &mut stop => { result?; break; }
        }
    }
    child.kill().await?;
    Ok(())
}
