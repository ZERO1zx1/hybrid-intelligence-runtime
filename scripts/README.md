# Local administration

`receipt_admin.py` creates SQLite snapshots, restores verified snapshots to a new path, exports ordered pages and applies explicit retention. Run it through `./hir backup DEST`, `./hir restore SOURCE DEST`, `./hir export --limit 100`, or `./hir retention YYYY-MM-DD`. Retention previews by default. Only `--apply` deletes receipts, including their FK-dependent outcomes. Never point restore at an active DB. These SQLite operations exclude the separate content-addressed blob directory.

Run `./hir journal verify` to validate the gateway task database. Use
`./hir journal backup PATH`, `./hir journal restore SNAPSHOT NEW_PATH` and
`./hir journal export --after 0 --limit 100` for gateway transitions. These
commands operate on the gateway task journal. The top-level backup, restore,
retention and export commands operate on the separate verified receipts database.
