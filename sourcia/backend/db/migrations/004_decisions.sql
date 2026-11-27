CREATE TABLE decisions (
    job_id       uuid        NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    candidate_id uuid        NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    decision     text        NOT NULL CHECK (decision IN ('shortlisted', 'rejected')),
    note         text,
    decided_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, candidate_id)
);