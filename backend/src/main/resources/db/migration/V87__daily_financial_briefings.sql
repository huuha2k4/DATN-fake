CREATE TABLE core.financial_briefing_preferences (
    user_id uuid PRIMARY KEY REFERENCES core.users(id) ON DELETE CASCADE,
    enabled boolean NOT NULL DEFAULT false,
    notify_at_eight boolean NOT NULL DEFAULT false
);

CREATE TABLE core.daily_financial_briefings (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES core.users(id) ON DELETE CASCADE,
    local_date date NOT NULL,
    timezone text NOT NULL,
    notify_at timestamptz NOT NULL,
    status text NOT NULL CHECK (status IN ('GENERATING', 'READY', 'FAILED')),
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    dismissed_at timestamptz,
    notified_at timestamptz,
    cooldown_until timestamptz,
    focus text CHECK (focus IN ('TRACK_ACTIVITY', 'REVIEW_SPENDING', 'PLAN_NEXT_WEEK', 'BUILD_BUFFER')),
    UNIQUE (user_id, local_date)
);

-- Bound background generation to one in-flight job across instances.
CREATE UNIQUE INDEX daily_financial_briefings_single_worker
    ON core.daily_financial_briefings ((1)) WHERE status = 'GENERATING';
CREATE INDEX daily_financial_briefings_notify_due
    ON core.daily_financial_briefings (notify_at) WHERE status = 'READY' AND notified_at IS NULL;
