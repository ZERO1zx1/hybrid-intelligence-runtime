mod scheduler;
use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, Path as RoutePath, State},
    http::{HeaderMap, StatusCode},
    response::{
        Html,
        sse::{Event, KeepAlive, Sse},
    },
    routing::{get, post},
};
use clap::Parser;
use scheduler::Scheduler;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{path::PathBuf, sync::Arc, time::Duration};
use sysinfo::System;
use tokio::{process::Command, time::timeout};
use tracing::info;

#[derive(Parser)]
struct Args {
    #[arg(long, default_value_t = 18094)]
    port: u16,
    #[arg(long, default_value_t = 18095)]
    backend_port: u16,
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

struct Gateway {
    client: reqwest::Client,
    scheduler: Arc<Scheduler>,
    request_timeout: Duration,
    event_slots: Arc<tokio::sync::Semaphore>,
    model: String,
    backend: String,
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
            serde_json::json!({"ready":ready,"available_memory_bytes":system.available_memory(),"model":state.model}),
        ),
    )
}

async fn events(
    State(state): State<Arc<Gateway>>,
) -> Result<
    Sse<impl futures_util::Stream<Item = Result<Event, std::convert::Infallible>>>,
    StatusCode,
> {
    let slot = state
        .event_slots
        .clone()
        .try_acquire_owned()
        .map_err(|_| StatusCode::TOO_MANY_REQUESTS)?;
    let mut changed = state.scheduler.subscribe();
    changed.mark_changed();
    let stream = futures_util::stream::unfold(
        (state, changed, slot),
        |(state, mut changed, slot)| async move {
            tokio::select! {
                _ = changed.changed() => {},
                _ = tokio::time::sleep(Duration::from_secs(2)) => {},
            }
            let (active, queued) = state.scheduler.counts();
            let mut system = System::new();
            system.refresh_memory();
            let data = serde_json::json!({"active":active,"queued":queued,
            "model":state.model,"available_memory_bytes":system.available_memory()});
            Some((
                Ok(Event::default().event("snapshot").data(data.to_string())),
                (state, changed, slot),
            ))
        },
    );
    Ok(Sse::new(stream).keep_alive(KeepAlive::default()))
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
    let ticket = state.scheduler.admit(request_id, priority)?;
    let outcome = timeout(state.request_timeout, async {
        ticket.ready().await?;
        tokio::select! {
            biased;
            _ = ticket.cancelled() => Err(StatusCode::CONFLICT),
            result = forward(&state, &body) => result,
        }
    })
    .await
    .map_err(|_| StatusCode::GATEWAY_TIMEOUT)??;
    let mut outcome = outcome;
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
    let status = state.scheduler.status(&id).ok_or(StatusCode::NOT_FOUND)?;
    Ok(Json(serde_json::json!({"task_id":id,"status":status})))
}

async fn cancel_task(
    State(state): State<Arc<Gateway>>,
    RoutePath(id): RoutePath<String>,
) -> StatusCode {
    if state.scheduler.cancel(&id) {
        StatusCode::ACCEPTED
    } else {
        StatusCode::NOT_FOUND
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
    object.insert("worker_model".into(), Value::String(state.model.clone()));
    Ok(value)
}

fn launch(args: &Args) -> Result<tokio::process::Child, Box<dyn std::error::Error + Send + Sync>> {
    let mut system = System::new();
    system.refresh_memory();
    if system.available_memory() < args.model.metadata()?.len() + 1024 * 1024 * 1024 {
        return Err("insufficient observed memory headroom".into());
    }
    let mut command = Command::new(&args.binary);
    command.arg("-m").arg(&args.model);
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
    let model = args
        .model
        .file_name()
        .ok_or("model has no filename")?
        .to_string_lossy()
        .into_owned();
    let backend_guard = std::net::TcpListener::bind(("127.0.0.1", args.backend_port))?;
    drop(backend_guard);
    let mut child = launch(&args)?;
    let state = Arc::new(Gateway {
        client: reqwest::Client::builder()
            .no_proxy()
            .timeout(Duration::from_millis(args.timeout_ms))
            .build()?,
        scheduler: Scheduler::new(usize::from(args.max_waiting)),
        event_slots: Arc::new(tokio::sync::Semaphore::new(16)),
        request_timeout: Duration::from_millis(args.timeout_ms),
        model,
        backend: format!("http://127.0.0.1:{}", args.backend_port),
    });
    let app = Router::new()
        .route(
            "/",
            get(|| async { Html(include_str!("../dashboard.html")) }),
        )
        .route("/health", get(health))
        .route("/events", get(events))
        .route("/tasks/{id}", get(task_status).delete(cancel_task))
        .route("/v1/chat/completions", post(completion))
        .layer(DefaultBodyLimit::max(32768))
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
                child = launch(&args)?;
            }
            result = &mut serve => { result?; break; }
            result = &mut stop => { result?; break; }
        }
    }
    child.kill().await?;
    Ok(())
}
