# Local administration

`receipt_admin.py` creates SQLite snapshots, restores verified snapshots to a new path, exports ordered pages and applies explicit retention. Run it through `./hir backup DEST`, `./hir restore SOURCE DEST`, `./hir export --limit 100`, or `./hir retention YYYY-MM-DD`. Retention previews by default. Only `--apply` deletes receipts, including their FK-dependent outcomes. Never point restore at an active DB. These SQLite operations exclude the separate content-addressed blob directory.
