CREATE TABLE IF NOT EXISTS scans (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT    NOT NULL,           -- ISO-8601 UTC
    cage    TEXT    NOT NULL DEFAULT '',
    status  TEXT    NOT NULL,           -- healthy | review | urgent | cant_tell
    result  TEXT    NOT NULL,           -- JSON blob (ScreenResult)
    thumb   BLOB,                       -- JPEG bytes (not base64)
    verdict TEXT                        -- correct | wrong | NULL
);

CREATE INDEX IF NOT EXISTS idx_scans_at ON scans (at);
CREATE INDEX IF NOT EXISTS idx_scans_status ON scans (status);
