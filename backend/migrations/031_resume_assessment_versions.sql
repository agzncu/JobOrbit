ALTER TABLE resume_assistant_records ADD COLUMN IF NOT EXISTS layout JSON;
ALTER TABLE resume_assistant_records ADD COLUMN IF NOT EXISTS assessment JSON;

CREATE TABLE IF NOT EXISTS resume_saved_versions (
    folder VARCHAR(80) NOT NULL,
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 3),
    resume_id VARCHAR(64) NOT NULL REFERENCES resume_assistant_records(id),
    saved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (folder, slot),
    UNIQUE (folder, resume_id)
);
