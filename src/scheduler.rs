use crate::journal::{Journal, TaskEvent};
use axum::http::StatusCode;
use std::sync::{Arc, Mutex};
use tokio::sync::watch;

struct Entry {
    id: String,
    priority: u8,
    active: bool,
    cancelled: bool,
    bypasses: u8,
}

pub struct Scheduler {
    entries: Mutex<Vec<Entry>>,
    capacity: usize,
    changes: watch::Sender<()>,
    journal: Mutex<Journal>,
}

impl Scheduler {
    pub fn new(max_waiting: usize, journal: Journal) -> Arc<Self> {
        let (changes, _) = watch::channel(());
        Arc::new(Self {
            entries: Mutex::new(Vec::new()),
            capacity: max_waiting + 1,
            changes,
            journal: Mutex::new(journal),
        })
    }

    pub fn admit(self: &Arc<Self>, id: Option<&str>, priority: u8) -> Result<Ticket, StatusCode> {
        let id = match id {
            Some(id)
                if !id.is_empty()
                    && id.len() <= 64
                    && id
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_') =>
            {
                id.to_owned()
            }
            Some(_) => return Err(StatusCode::BAD_REQUEST),
            None => self
                .journal
                .lock()
                .unwrap()
                .generated_id()
                .map_err(storage_error)?,
        };
        let mut entries = self.entries.lock().unwrap();
        if entries.iter().any(|entry| entry.id == id) {
            return Err(StatusCode::CONFLICT);
        }
        if entries.len() >= self.capacity {
            return Err(StatusCode::TOO_MANY_REQUESTS);
        }
        self.record(&id, "queued")?;
        entries.push(Entry {
            id: id.clone(),
            priority,
            active: false,
            cancelled: false,
            bypasses: 0,
        });
        self.changes.send_replace(());
        Ok(Ticket {
            scheduler: self.clone(),
            id,
            finalized: false,
        })
    }

    pub fn subscribe(&self) -> watch::Receiver<()> {
        self.changes.subscribe()
    }

    pub fn counts(&self) -> (usize, usize) {
        let entries = self.entries.lock().unwrap();
        let active = entries.iter().filter(|entry| entry.active).count();
        let queued = entries
            .iter()
            .filter(|entry| !entry.active && !entry.cancelled)
            .count();
        (active, queued)
    }

    pub fn status(&self, id: &str) -> Option<&'static str> {
        self.entries
            .lock()
            .unwrap()
            .iter()
            .find(|entry| entry.id == id)
            .map(|entry| {
                if entry.cancelled {
                    "cancelling"
                } else if entry.active {
                    "active"
                } else {
                    "queued"
                }
            })
    }

    pub fn durable_status(&self, id: &str) -> Result<Option<String>, StatusCode> {
        self.journal
            .lock()
            .unwrap()
            .status(id)
            .map_err(storage_error)
    }

    pub fn cursor_bounds(&self) -> Result<(i64, i64), StatusCode> {
        self.journal
            .lock()
            .unwrap()
            .cursor_bounds()
            .map_err(storage_error)
    }

    pub fn events(&self, after: i64, limit: u16) -> Result<Vec<TaskEvent>, StatusCode> {
        self.journal
            .lock()
            .unwrap()
            .events(after, limit)
            .map_err(storage_error)
    }

    fn record(&self, id: &str, status: &str) -> Result<(), StatusCode> {
        self.journal
            .lock()
            .unwrap()
            .record(id, status)
            .map_err(storage_error)
    }

    pub fn cancel(&self, id: &str) -> Result<bool, StatusCode> {
        let mut entries = self.entries.lock().unwrap();
        let Some(entry) = entries.iter_mut().find(|entry| entry.id == id) else {
            return Ok(false);
        };
        if !entry.cancelled {
            self.record(id, "cancelling")?;
            entry.cancelled = true;
            self.changes.send_replace(());
        }
        Ok(true)
    }
}

fn storage_error(error: rusqlite::Error) -> StatusCode {
    tracing::error!(%error, "task journal operation failed");
    StatusCode::SERVICE_UNAVAILABLE
}

pub struct Ticket {
    scheduler: Arc<Scheduler>,
    id: String,
    finalized: bool,
}

impl Ticket {
    pub fn id(&self) -> &str {
        &self.id
    }

    pub async fn ready(&self) -> Result<(), StatusCode> {
        let mut changes = self.scheduler.changes.subscribe();
        loop {
            {
                let mut entries = self.scheduler.entries.lock().unwrap();
                let me = entries
                    .iter()
                    .position(|entry| entry.id == self.id)
                    .unwrap();
                if entries[me].cancelled {
                    return Err(StatusCode::CONFLICT);
                }
                if !entries.iter().any(|entry| entry.active) {
                    let best = entries
                        .iter()
                        .enumerate()
                        .filter(|(_, entry)| !entry.cancelled)
                        .min_by_key(|(index, entry)| {
                            (
                                entry.bypasses < 4,
                                std::cmp::Reverse(if entry.bypasses >= 4 {
                                    0
                                } else {
                                    entry.priority
                                }),
                                *index,
                            )
                        })
                        .map(|(index, _)| index);
                    if best == Some(me) {
                        self.scheduler.record(&self.id, "active")?;
                        for entry in &mut entries[..me] {
                            if !entry.cancelled {
                                entry.bypasses = entry.bypasses.saturating_add(1);
                            }
                        }
                        entries[me].active = true;
                        self.scheduler.changes.send_replace(());
                        return Ok(());
                    }
                }
            }
            let _ = changes.changed().await;
        }
    }

    pub fn finish(&mut self, status: &'static str) -> Result<(), StatusCode> {
        let mut entries = self.scheduler.entries.lock().unwrap();
        let cancelled = entries
            .iter()
            .any(|entry| entry.id == self.id && entry.cancelled);
        self.scheduler
            .record(&self.id, if cancelled { "cancelled" } else { status })?;
        entries.retain(|entry| entry.id != self.id);
        self.finalized = true;
        self.scheduler.changes.send_replace(());
        if cancelled {
            return Err(StatusCode::CONFLICT);
        }
        Ok(())
    }

    pub async fn cancelled(&self) {
        let mut changes = self.scheduler.changes.subscribe();
        while self.scheduler.status(&self.id) != Some("cancelling") {
            let _ = changes.changed().await;
        }
    }
}

impl Drop for Ticket {
    fn drop(&mut self) {
        if !self.finalized && self.finish("interrupted").is_err() && !self.finalized {
            self.scheduler
                .entries
                .lock()
                .unwrap()
                .retain(|entry| entry.id != self.id);
            self.scheduler.changes.send_replace(());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn older_low_priority_task_cannot_be_bypassed_forever() {
        let queue = Scheduler::new(3, Journal::in_memory());
        let initial = queue.admit(Some("initial"), 2).unwrap();
        initial.ready().await.unwrap();
        let old = queue.admit(Some("old"), 0).unwrap();
        drop(initial);
        for _ in 0..4 {
            let urgent = queue.admit(Some("urgent"), 2).unwrap();
            tokio::time::timeout(std::time::Duration::from_millis(100), urgent.ready())
                .await
                .unwrap()
                .unwrap();
            drop(urgent);
        }
        let urgent = queue.admit(Some("urgent"), 2).unwrap();
        tokio::time::timeout(std::time::Duration::from_millis(100), old.ready())
            .await
            .unwrap()
            .unwrap();
        assert_eq!(queue.status(urgent.id()), Some("queued"));
    }
}
