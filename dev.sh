#!/usr/bin/env bash
docker run --rm --platform linux/amd64 \
  -v "$(dirname "$0")":/work \
  -w /work \
  python:3.11-slim \
  python "$@"
