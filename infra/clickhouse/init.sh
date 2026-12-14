#!/bin/bash
(
  set -eu
  for password in "$CLICKHOUSE_PASSWORD" "$CH_READER_PASSWORD" "$CH_WRITER_PASSWORD"; do
    [[ "$password" =~ ^[a-f0-9]{48}$ ]] || exit 1
  done
  clickhouse-client --host 127.0.0.1 --user "$CLICKHOUSE_USER" --multiquery <<SQL
CREATE DATABASE IF NOT EXISTS streamify;
CREATE USER IF NOT EXISTS streamlit_reader IDENTIFIED WITH sha256_password BY '$CH_READER_PASSWORD';
CREATE USER IF NOT EXISTS spark_writer IDENTIFIED WITH sha256_password BY '$CH_WRITER_PASSWORD';
GRANT SELECT ON streamify.* TO streamlit_reader;
GRANT SELECT, INSERT, CREATE TABLE ON streamify.* TO spark_writer;
SQL
)
