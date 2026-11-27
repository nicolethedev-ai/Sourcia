CREATE TABLE jobs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    raw_text            text        NOT NULL,
    extraction          jsonb,
    unverified_evidence jsonb       NOT NULL DEFAULT '[]'::jsonb,
    status              text        NOT NULL DEFAULT 'draft'
                        CHECK (status IN ('draft', 'confirmed')),
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE candidates (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name     text        NOT NULL,
    headline      text,
    location_city text,
    availability  text        NOT NULL DEFAULT 'unknown'
                  CHECK (availability IN
                         ('immediately', '2_weeks', '1_month', 'not_looking', 'unknown')),
    summary       text,
    source        text        NOT NULL DEFAULT 'synthetic',
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE experiences (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid  NOT NULL REFERENCES candidates (id) ON DELETE CASCADE,
    company      text  NOT NULL,
    title        text  NOT NULL,
    start_date   date  NOT NULL,
    end_date     date,                       -- NULL nghĩa là đang làm
    description  text,
    skills       text[] NOT NULL DEFAULT '{}',
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE INDEX idx_experiences_candidate ON experiences (candidate_id);
CREATE INDEX idx_experiences_skills    ON experiences USING GIN (skills);
CREATE INDEX idx_candidates_location   ON candidates (location_city);