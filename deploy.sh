#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# KIRA — one-command production deploy
# Usage:
#   curl -fsSL https://github.com/YOUR_ORG/kira/raw/main/deploy.sh | bash
#   # or locally:
#   ./deploy.sh
#
# Prerequisites:
#   - Docker & Docker Compose plugin installed on the VPS
#   - A domain's A/AAAA record pointing to this server
#   - Ports 80 and 443 open in the firewall
# ─────────────────────────────────────────────────────────────

set -euo pipefail

REPO_URL="https://github.com/KIRA-L001/AI-for-Industrial-Knowledge-Intelligence.git"
DEPLOY_DIR="${HOME}/kira"
ENV_FILE="${DEPLOY_DIR}/.env.prod"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

# ── 1. Check prerequisites ────────────────────────────────
info "Checking prerequisites..."

if ! command -v docker &>/dev/null; then
    error "Docker is not installed."
    echo "  Install: curl -fsSL https://get.docker.com | bash"
    exit 1
fi

if ! docker compose version &>/dev/null; then
    error "Docker Compose plugin is not installed."
    exit 1
fi

# ── 2. Clone or pull the repository ────────────────────────
if [ -d "${DEPLOY_DIR}" ]; then
    info "Updating existing deployment at ${DEPLOY_DIR}..."
    cd "${DEPLOY_DIR}"
    git pull
else
    info "Cloning repository to ${DEPLOY_DIR}..."
    git clone "${REPO_URL}" "${DEPLOY_DIR}"
    cd "${DEPLOY_DIR}"
fi

# ── 3. Check .env.prod ─────────────────────────────────────
if [ ! -f "${ENV_FILE}" ]; then
    warn ".env.prod not found at ${ENV_FILE}"
    echo ""
    echo "  Create it from the example:"
    echo "    cp ${DEPLOY_DIR}/.env.prod.example ${ENV_FILE}"
    echo "    nano ${ENV_FILE}"
    echo ""
    echo "  Then re-run this script."
    exit 1
fi

# ── 4. Create required Docker volumes (if missing) ─────────
info "Ensuring Docker volumes exist..."
docker volume inspect kira-prod_postgres_data &>/dev/null || docker volume create kira-prod_postgres_data
docker volume inspect kira-prod_redis_data &>/dev/null || docker volume create kira-prod_redis_data
docker volume inspect kira-prod_neo4j_data &>/dev/null || docker volume create kira-prod_neo4j_data
docker volume inspect kira-prod_qdrant_data &>/dev/null || docker volume create kira-prod_qdrant_data
docker volume inspect kira-prod_minio_data &>/dev/null || docker volume create kira-prod_minio_data
docker volume inspect kira-prod_caddy_data &>/dev/null || docker volume create kira-prod_caddy_data
docker volume inspect kira-prod_caddy_config &>/dev/null || docker volume create kira-prod_caddy_config

# ── 5. Build and start ─────────────────────────────────────
info "Building images (this may take a while on first run)..."
docker compose \
    -f docker/docker-compose.prod.yml \
    --env-file "${ENV_FILE}" \
    up -d --build

# ── 6. Show status ─────────────────────────────────────────
echo ""
info "Deployment complete! Services:"
docker compose \
    -f docker/docker-compose.prod.yml \
    --env-file "${ENV_FILE}" \
    ps

echo ""
info "Logs:  docker compose -f docker/docker-compose.prod.yml logs -f"
info "Visit: https://$(grep ^DOMAIN "${ENV_FILE}" | cut -d= -f2 | head -1)"
