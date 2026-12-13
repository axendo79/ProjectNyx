CREATE TABLE o3_builds (
    projector_version TEXT PRIMARY KEY CHECK (projector_version IN ('2','3','4')),
    index_format TEXT NOT NULL CHECK (index_format = 'nyx-o3-index/1'),
    log_position INTEGER NOT NULL CHECK (typeof(log_position) = 'integer' AND log_position >= 0),
    event_id TEXT,
    event_hash TEXT,
    CHECK ((log_position = 0 AND event_id IS NULL AND event_hash IS NULL)
        OR (log_position > 0 AND event_id IS NOT NULL AND event_hash IS NOT NULL))
);
CREATE TABLE o3_subjects (
    projector_version TEXT NOT NULL CHECK (projector_version IN ('2','3','4')),
    subject_id TEXT NOT NULL,
    subject_key BLOB NOT NULL CHECK (typeof(subject_key) = 'blob'),
    lifecycle_status TEXT NOT NULL CHECK (lifecycle_status IN ('current','historical')),
    constituting_mention_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (projector_version, subject_id),
    UNIQUE (projector_version, subject_key)
);
CREATE TABLE o3_mentions (
    projector_version TEXT NOT NULL CHECK (projector_version IN ('2','3','4')),
    mention_id TEXT NOT NULL,
    mention_key BLOB NOT NULL CHECK (typeof(mention_key) = 'blob'),
    subject_id TEXT NOT NULL,
    text_bytes BLOB NOT NULL CHECK (typeof(text_bytes) = 'blob'),
    event_id TEXT NOT NULL,
    PRIMARY KEY (projector_version, mention_id),
    UNIQUE (projector_version, mention_key),
    FOREIGN KEY (projector_version, subject_id)
        REFERENCES o3_subjects(projector_version, subject_id)
);
CREATE TABLE o3_beliefs (
    projector_version TEXT NOT NULL CHECK (projector_version IN ('2','3','4')),
    belief_id TEXT NOT NULL,
    belief_key BLOB NOT NULL CHECK (typeof(belief_key) = 'blob'),
    subject_id TEXT NOT NULL,
    property_id TEXT NOT NULL,
    property_key BLOB NOT NULL CHECK (typeof(property_key) = 'blob'),
    lifecycle_status TEXT NOT NULL CHECK (lifecycle_status IN ('current','historical')),
    PRIMARY KEY (projector_version, belief_id),
    UNIQUE (projector_version, belief_key),
    FOREIGN KEY (projector_version, subject_id)
        REFERENCES o3_subjects(projector_version, subject_id)
);
CREATE INDEX idx_o3_mentions_text ON o3_mentions
    (projector_version, text_bytes, mention_key);
CREATE INDEX idx_o3_mentions_subject ON o3_mentions
    (projector_version, subject_id, mention_key);
CREATE INDEX idx_o3_subjects_lifecycle ON o3_subjects
    (projector_version, lifecycle_status, subject_key);
CREATE INDEX idx_o3_beliefs_subject ON o3_beliefs
    (projector_version, subject_id, lifecycle_status, belief_key);
CREATE INDEX idx_o3_beliefs_property ON o3_beliefs
    (projector_version, property_key, lifecycle_status, belief_key);
CREATE INDEX idx_o3_beliefs_subject_property ON o3_beliefs
    (projector_version, subject_id, property_key, lifecycle_status, belief_key);
CREATE INDEX idx_o3_event_profile ON events (schema_version);
