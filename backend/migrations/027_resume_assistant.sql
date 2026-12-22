-- Drafts and advice are separate from candidate_profile and job scores.
CREATE TABLE IF NOT EXISTS resume_assistant_records (
    id VARCHAR(64) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    extracted_text TEXT NOT NULL,
    sections JSON NOT NULL,
    suggestions JSON,
    parse_model VARCHAR(200) NOT NULL,
    suggestions_model VARCHAR(200),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
