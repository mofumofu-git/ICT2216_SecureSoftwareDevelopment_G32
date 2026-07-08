#!/usr/bin/env bash
# Linux twin of run_tests.cmd — runs the pytest suite with ephemeral secrets.
#
# Self-contained so it works on a fresh EC2 host: it creates/reuses a local
# virtualenv (.venv, gitignored) and installs the app + test requirements, then
# runs the same suite the CI does. Requires python3 (3.10+) on the instance.
#
# Invoked on the EC2 instance by the "Deploy to EC2" workflow after the stack
# is (re)started, so a red run in the Actions tab flags a broken deploy.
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

