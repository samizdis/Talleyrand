#!/bin/sh
# A self-hosted instance should start with no configuration at all. The one
# value the server refuses to run without is JWT_SECRET_KEY, so when none is
# given, generate one on first start and keep it in the data volume: sessions
# then survive restarts, and the secret never leaves the container.
set -eu

if [ -z "${JWT_SECRET_KEY:-}" ]; then
    secret_file="${JWT_SECRET_FILE:-/data/jwt_secret_key}"
    if [ ! -s "$secret_file" ]; then
        mkdir -p "$(dirname "$secret_file")"
        umask 077
        python3 -c 'import secrets; print(secrets.token_hex(32))' > "$secret_file"
        echo "No JWT_SECRET_KEY given; generated one and saved it to $secret_file" >&2
    fi
    JWT_SECRET_KEY="$(cat "$secret_file")"
    export JWT_SECRET_KEY
fi

exec "$@"
