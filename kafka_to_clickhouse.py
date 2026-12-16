"""EventSim JSON -> minute play counts. Set CH_WRITER_PASSWORD before running.

Example for Spark 4.2.0 with Scala 2.13:
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.2.0 kafka_to_clickhouse.py

Keep the checkpoint and table together. Use FINAL when reading current counts:
SELECT artist, song, sum(plays) AS total FROM streamify.agg_song_minute FINAL
WHERE minute >= toStartOfMinute(now()) - INTERVAL 15 MINUTE
  AND minute < toStartOfMinute(now())
GROUP BY artist, song ORDER BY total DESC LIMIT 10
"""

import os
from pathlib import Path
from urllib.request import Request, urlopen


TABLES = ("agg_song_minute", "agg_geo_song_minute", "agg_audience_minute")
DDL = (Path(__file__).resolve().parent / "streamlit" / "data_model.sql").read_text(encoding="utf8")


def execute(sql, data=b""):
    request = Request(
        os.getenv("CH_URL", "http://127.0.0.1:8123/"),
        data=sql.encode() + b"\n" + data,
        headers={
            "X-ClickHouse-User": "spark_writer",
            "X-ClickHouse-Key": os.environ["CH_WRITER_PASSWORD"],
            "Content-Type": "application/octet-stream",
        },
    )
    with urlopen(request, timeout=60) as response:
        result = response.read()
        if result.strip():
            raise RuntimeError(result[:1000].decode(errors="replace"))


def aggregate(source):
    from pyspark.sql import functions as F

    schema = ("ts LONG, sessionId LONG, itemInSession LONG, userId LONG, "
              "artist STRING, song STRING, state STRING, city STRING, level STRING")
    events = (
        source.select(F.from_json(F.col("value").cast("string"), schema).alias("e"))
        .select("e.*")
        .filter("ts BETWEEN 1 AND 4294967295999 AND trim(song) <> '' AND trim(artist) <> '' "
                "AND sessionId IS NOT NULL AND itemInSession IS NOT NULL")
        .fillna({"state": "", "city": "", "level": "unknown"})
        .withColumn("event_time", F.expr("timestamp_millis(ts)"))
        .withWatermark("event_time", "10 minutes")
        .dropDuplicates(["event_time", "sessionId", "itemInSession"])
    )

    # Expand each event to three keys, sharing one Kafka offset/checkpoint.
    def key(table, fields):
        return F.struct(F.lit(table).alias("target"), *[
            (F.col(name) if name in fields else F.lit(None).cast("string")).alias(name)
            for name in ("artist", "song", "level", "state", "city")
        ])

    keys = F.array(
        key(TABLES[0], ("artist", "song", "level")),
        key(TABLES[1], ("artist", "song", "state", "city")),
        key(TABLES[2], ("level",)),
    )
    return (
        events.select("event_time", "userId", F.explode(keys).alias("k"))
        .groupBy(F.window("event_time", "1 minute"), "k")
        .agg(F.count("*").alias("plays"),
             F.collect_set(F.when(F.col("k.target") == TABLES[2], F.col("userId"))).alias("user_ids"))
    )


def write_batch(batch, batch_id):
    from pyspark.sql import functions as F

    rows = batch.select(
        F.col("window.start").cast("long").alias("minute"), "k.*",
        "plays", "user_ids", F.lit(batch_id).alias("batch_id"),
    ).persist()
    try:
        for table in TABLES:
            subset = rows.filter(F.col("target") == table)
            fields = {
                TABLES[0]: ["artist", "song", "level", "plays"],
                TABLES[1]: ["artist", "song", "state", "city", "plays"],
                TABLES[2]: ["level", "user_ids"],
            }[table]
            insert(table, subset.select("minute", *fields, "batch_id"))
    finally:
        rows.unpersist()


def insert(table, rows):
    sql = f"INSERT INTO streamify.{table} FORMAT JSONEachRow"
    buffer = bytearray()
    for row in rows.toJSON().toLocalIterator():
        buffer.extend(row.encode("utf-8") + b"\n")
        if len(buffer) >= 4 * 1024 * 1024:
            execute(sql, bytes(buffer))
            buffer.clear()
    if buffer:
        execute(sql, bytes(buffer))


def main():
    from pyspark.sql import SparkSession

    if not os.getenv("CH_WRITER_PASSWORD"):
        env = Path(__file__).resolve().parent / "infra" / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8-sig").splitlines():
                if line.startswith("CH_WRITER_PASSWORD="):
                    os.environ["CH_WRITER_PASSWORD"] = line.split("=", 1)[1].strip().strip(chr(34)).strip("'")
        if not os.getenv("CH_WRITER_PASSWORD"):
            raise RuntimeError("Set CH_WRITER_PASSWORD")
    for statement in DDL.split(";"):
        if statement.strip():
            execute(statement.strip())
    spark = (
        SparkSession.builder.appName("StreamifySongMinute")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", os.getenv("SHUFFLE_PARTITIONS", "4"))
        .getOrCreate()
    )
    checkpoint = Path(__file__).resolve().parent / ".checkpoints" / "streamify_three_v1"
    try:
        source = (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", os.getenv(
                "KAFKA_BOOTSTRAP_SERVERS", "127.0.0.1:19092,127.0.0.1:19093,127.0.0.1:19094"
            ))
            .option("subscribe", os.getenv("KAFKA_TOPIC", "listen_events"))
            .option("startingOffsets", "earliest")
            .option("maxOffsetsPerTrigger", "50000")
            .load()
        )
        query = (
            aggregate(source).writeStream.outputMode("update")
            .option("checkpointLocation", os.getenv("CHECKPOINT_LOCATION", checkpoint.as_uri()))
            .trigger(processingTime="10 seconds")
            .foreachBatch(write_batch)
            .start()
        )
        query.awaitTermination()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
