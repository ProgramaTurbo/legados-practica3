#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker compose up --build -d
echo 'Aplicación: http://localhost:8083'
