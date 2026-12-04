#!/bin/sh
set -eu

api_base_url="${API_BASE_URL:-/api/v1}"
case "$api_base_url" in
  *[!A-Za-z0-9._:/-]*) echo "API_BASE_URL contains unsupported characters" >&2; exit 1 ;;
esac

printf 'window.MEDIRECALL_CONFIG = { apiBaseUrl: "%s" };\n' "$api_base_url" \
  > /usr/share/nginx/html/runtime-config.js
