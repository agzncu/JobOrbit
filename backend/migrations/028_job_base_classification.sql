-- Base classification only; historical jobs remain pending with no invented grade.
-- Identity remains job_snapshots.id and existing UNIQUE(source, source_ref).
ALTER TABLE job_snapshots
    ADD COLUMN IF NOT EXISTS classification_status VARCHAR(16) NOT NULL DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS relevance_grade VARCHAR(1),
    ADD COLUMN IF NOT EXISTS base_grade VARCHAR(1),
    ADD COLUMN IF NOT EXISTS classification_decision VARCHAR(16),
    ADD COLUMN IF NOT EXISTS exclusion_reason TEXT,
    ADD COLUMN IF NOT EXISTS classification_rule_version VARCHAR(128),
    ADD COLUMN IF NOT EXISTS classification_input_hash VARCHAR(64),
    ADD COLUMN IF NOT EXISTS classified_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS classification_result JSON NOT NULL DEFAULT '{}'::json;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_job_base_classification_status' AND conrelid = 'job_snapshots'::regclass) THEN
        ALTER TABLE job_snapshots ADD CONSTRAINT ck_job_base_classification_status CHECK (classification_status IN ('pending', 'ready', 'failed'));
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_job_base_relevance_grade' AND conrelid = 'job_snapshots'::regclass) THEN
        ALTER TABLE job_snapshots ADD CONSTRAINT ck_job_base_relevance_grade CHECK (relevance_grade IS NULL OR relevance_grade IN ('A', 'B', 'C'));
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_job_base_grade' AND conrelid = 'job_snapshots'::regclass) THEN
        ALTER TABLE job_snapshots ADD CONSTRAINT ck_job_base_grade CHECK (base_grade IS NULL OR base_grade IN ('A', 'B', 'C'));
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_job_base_decision' AND conrelid = 'job_snapshots'::regclass) THEN
        ALTER TABLE job_snapshots ADD CONSTRAINT ck_job_base_decision CHECK (classification_decision IS NULL OR classification_decision IN ('eligible', 'excluded'));
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_job_base_ready' AND conrelid = 'job_snapshots'::regclass) THEN
        ALTER TABLE job_snapshots ADD CONSTRAINT ck_job_base_ready CHECK (classification_status <> 'ready' OR (relevance_grade IS NOT NULL AND classification_rule_version IS NOT NULL AND classification_input_hash IS NOT NULL AND classified_at IS NOT NULL AND classification_decision IS NOT NULL AND ((classification_decision = 'eligible' AND base_grade IS NOT NULL AND exclusion_reason IS NULL) OR (classification_decision = 'excluded' AND base_grade IS NULL AND exclusion_reason IS NOT NULL AND length(exclusion_reason) > 0))));
    END IF;
END $$;
