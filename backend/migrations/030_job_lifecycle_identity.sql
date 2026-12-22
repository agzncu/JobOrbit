CREATE TABLE IF NOT EXISTS job_lifecycle_identity_links (
 job_id VARCHAR(128) PRIMARY KEY REFERENCES job_snapshots(id),
 group_id VARCHAR(128) NOT NULL, reviewer VARCHAR(255) NOT NULL, evidence JSON NOT NULL
);
