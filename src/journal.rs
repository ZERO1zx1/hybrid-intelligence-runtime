use rusqlite::{Connection, OptionalExtension, params};
use serde::Serialize;
use std::{
    fs::{File, OpenOptions},
    os::unix::fs::OpenOptionsExt,
    path::Path,
    time::Duration,
};

const RETAINED_EVENTS: i64 = 4096;

pub struct Journal {
    db: Connection,
    _owner: Option<File>,
}

#[derive(Serialize)]
pub struct TaskEvent {
    pub sequence: i64,
    pub task_id: String,
    pub status: String,
    pub at: String,
}

impl Journal {
    pub fn open(path: &Path) -> Result<Self, Box<dyn std::error::Error + Send + Sync>> {
        let lock = OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .mode(0o600)
            .open(path.with_extension("lock"))?;
        lock.try_lock()
            .map_err(|err| format!("task journal already owned or inaccessible: {err}"))?;
        OpenOptions::new()
            .create(true)
            .truncate(false)
            .write(true)
            .mode(0o600)
            .open(path)?;
        let db = Connection::open(path)?;
        db.busy_timeout(Duration::from_millis(150))?;
        db.execute_batch("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL;")?;
        let mut journal = Self {
            db,
            _owner: Some(lock),
        };
        journal.migrate()?;
        journal.recover()?;
        Ok(journal)
    }

    #[cfg(test)]
    pub fn in_memory() -> Self {
        let mut journal = Self {
            db: Connection::open_in_memory().unwrap(),
            _owner: None,
        };
        journal.migrate().unwrap();
        journal
    }

    fn migrate(&mut self) -> rusqlite::Result<()> {
        let version: i64 = self
            .db
            .pragma_query_value(None, "user_version", |row| row.get(0))?;
        match version {
            0 => self.db.execute_batch(
                "BEGIN IMMEDIATE;
                 CREATE TABLE gateway_task(
                    task_id TEXT PRIMARY KEY NOT NULL, status TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                 CREATE TABLE gateway_event(
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                    status TEXT NOT NULL, at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                 PRAGMA user_version=1;
                 COMMIT;",
            ),
            1 => Ok(()),
            _ => Err(rusqlite::Error::InvalidQuery),
        }
    }

    fn recover(&mut self) -> rusqlite::Result<()> {
        let tx = self.db.transaction()?;
        tx.execute(
            "INSERT INTO gateway_event(task_id,status)
            SELECT task_id,'interrupted' FROM gateway_task
            WHERE status IN ('queued','active','cancelling') ORDER BY task_id",
            [],
        )?;
        tx.execute(
            "UPDATE gateway_task SET status='interrupted',updated_at=CURRENT_TIMESTAMP
            WHERE status IN ('queued','active','cancelling')",
            [],
        )?;
        Self::prune(&tx)?;
        tx.commit()
    }

    fn prune(db: &Connection) -> rusqlite::Result<()> {
        db.execute(
            "DELETE FROM gateway_event WHERE sequence <=
            (SELECT MAX(sequence)-?1 FROM gateway_event)",
            [RETAINED_EVENTS],
        )?;
        Ok(())
    }

    pub fn record(&mut self, id: &str, status: &str) -> rusqlite::Result<()> {
        let tx = self.db.transaction()?;
        tx.execute(
            "INSERT INTO gateway_task(task_id,status) VALUES (?1,?2)
            ON CONFLICT(task_id) DO UPDATE SET status=excluded.status,updated_at=CURRENT_TIMESTAMP",
            params![id, status],
        )?;
        tx.execute(
            "INSERT INTO gateway_event(task_id,status) VALUES (?1,?2)",
            params![id, status],
        )?;
        Self::prune(&tx)?;
        tx.commit()
    }

    pub fn status(&self, id: &str) -> rusqlite::Result<Option<String>> {
        self.db
            .query_row(
                "SELECT status FROM gateway_task WHERE task_id=?1",
                [id],
                |row| row.get(0),
            )
            .optional()
    }

    pub fn cursor_bounds(&self) -> rusqlite::Result<(i64, i64)> {
        self.db.query_row(
            "SELECT COALESCE(MIN(sequence),0),COALESCE(MAX(sequence),0) FROM gateway_event",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
    }

    pub fn events(&self, after: i64, limit: u16) -> rusqlite::Result<Vec<TaskEvent>> {
        let mut statement = self.db.prepare(
            "SELECT sequence,task_id,status,at FROM gateway_event
            WHERE sequence>?1 ORDER BY sequence LIMIT ?2",
        )?;
        statement
            .query_map(params![after, limit], |row| {
                Ok(TaskEvent {
                    sequence: row.get(0)?,
                    task_id: row.get(1)?,
                    status: row.get(2)?,
                    at: row.get(3)?,
                })
            })?
            .collect()
    }

    pub fn generated_id(&self) -> rusqlite::Result<String> {
        self.db.query_row(
            "SELECT 'generated:' || lower(hex(randomblob(16)))",
            [],
            |row| row.get(0),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn independent_readers_only_see_committed_transitions() {
        let mut journal = Journal::in_memory();
        journal.record("sample", "queued").unwrap();
        let invalid = journal.db.execute_batch(
            "CREATE TRIGGER reject_event BEFORE INSERT ON gateway_event BEGIN SELECT RAISE(ABORT,'test'); END;",
        );
        invalid.unwrap();
        assert!(journal.record("sample", "active").is_err());
        assert_eq!(journal.status("sample").unwrap().as_deref(), Some("queued"));
        let events = journal.events(0, 10).unwrap();
        assert_eq!(events.len(), 1);
        assert_eq!(events[0].status, "queued");
    }

    #[test]
    fn transient_requests_are_interrupted_and_event_window_is_bounded() {
        let mut journal = Journal::in_memory();
        journal.record("interrupted", "active").unwrap();
        journal.record("done", "completed").unwrap();
        journal.recover().unwrap();
        assert_eq!(
            journal.status("interrupted").unwrap().as_deref(),
            Some("interrupted")
        );
        assert_eq!(
            journal.status("done").unwrap().as_deref(),
            Some("completed")
        );
        for _ in 0..RETAINED_EVENTS {
            journal.record("done", "completed").unwrap();
        }
        let (first, last) = journal.cursor_bounds().unwrap();
        assert_eq!(last - first + 1, RETAINED_EVENTS);
        assert_eq!(journal.events(first, 1).unwrap()[0].sequence, first + 1);
    }
}
