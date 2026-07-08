#!/usr/bin/env bash
# Bash File to manually check for code integration
set -euo pipefail

cd "$(dirname "$0")"

# Generate throwaway secrets only if they aren't already provided. These never
# leave the process; the suite needs them because create_app() fails closed.
: "${FLASK_SECRET_KEY:=$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')}"
: "${INTERNAL_TOKEN:=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')}"
: "${DATA_ENCRYPTION_KEY:=$(python3 -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())')}"
export FLASK_SECRET_KEY INTERNAL_TOKEN DATA_ENCRYPTION_KEY

# Reuse the venv across deploys so pip only does real work when deps change.
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

python -m pip install --quiet --upgrade pip
python -m pip install --quiet \
    -r flask_discussion_frontend/requirements.txt \
    -r flask_discussion_backend/requirements.txt \
    -r flask_admin_frontend/requirements.txt \
    -r flask_admin_backend/requirements.txt \
    -r tests/requirements.txt

python -m pytest tests -v

