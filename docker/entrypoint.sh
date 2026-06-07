#!/bin/sh
set -e

mkdir -p \
  /app/data/chroma \
  /app/data/uploads \
  /app/data/memory \
  /app/data/documents

exec "$@"
