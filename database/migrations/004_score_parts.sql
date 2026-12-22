-- NULL rule_score marks older reports without a stored breakdown.
ALTER TABLE analysis_results
    ADD COLUMN IF NOT EXISTS rule_score DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS opinion_limit DOUBLE PRECISION;
