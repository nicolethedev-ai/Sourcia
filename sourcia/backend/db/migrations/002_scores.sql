CREATE TABLE scores (
    job_id            uuid         NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    candidate_id      uuid         NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    total             numeric(5,1),
    coverage          numeric(4,3) NOT NULL,
    gate              text         NOT NULL CHECK (gate IN ('passed', 'failed', 'unknown')),
    criteria          jsonb        NOT NULL,
    flags             jsonb        NOT NULL DEFAULT '[]'::jsonb,
    must_have_missing jsonb        NOT NULL DEFAULT '[]'::jsonb,
    created_at        timestamptz  NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, candidate_id)
);

CREATE INDEX idx_scores_job_total ON scores (job_id, total DESC NULLS LAST);