#!/bin/sh
set -eu

api_base_url="${API_BASE_URL:-/api/v1}"
meta_embedded_signup_config_id="${META_EMBEDDED_SIGNUP_CONFIG_ID:-}"
case "$api_base_url" in
  *[!A-Za-z0-9._:/-]*) echo "API_BASE_URL contains unsupported characters" >&2; exit 1 ;;
esac
case "$meta_embedded_signup_config_id" in
  *[!0-9]*) echo "META_EMBEDDED_SIGNUP_CONFIG_ID must contain only digits" >&2; exit 1 ;;
esac

printf 'window.MEDIRECALL_CONFIG = { apiBaseUrl: "%s", metaEmbeddedSignupConfigId: "%s" };\n' \
  "$api_base_url" "$meta_embedded_signup_config_id" \
  > /usr/share/nginx/html/runtime-config.js
