CREATE TABLE IF NOT EXISTS streamify.agg_song_minute (
    minute DateTime('UTC'),
    artist String,
    song String,
    level LowCardinality(String),
    plays UInt64,
    batch_id UInt64
) ENGINE = ReplacingMergeTree(batch_id)
PARTITION BY toYYYYMM(minute)
ORDER BY (minute, artist, song, level);

CREATE TABLE IF NOT EXISTS streamify.agg_geo_song_minute (
    minute DateTime('UTC'),
    artist String,
    song String,
    state LowCardinality(String),
    city String,
    plays UInt64,
    batch_id UInt64
) ENGINE = ReplacingMergeTree(batch_id)
PARTITION BY toYYYYMM(minute)
ORDER BY (minute, artist, song, state, city);

CREATE TABLE IF NOT EXISTS streamify.agg_audience_minute (
    minute DateTime('UTC'),
    level LowCardinality(String),
    user_ids Array(Int64),
    batch_id UInt64
) ENGINE = ReplacingMergeTree(batch_id)
PARTITION BY toYYYYMM(minute)
ORDER BY (minute, level);
