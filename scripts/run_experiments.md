# P4b E1–E3 experiments (run from repository root in WSL2/Git Bash)
# Set the local lab account before running; use the sample account created by api/db/002_users.sql.
export LOGIN_USERNAME="petugas.ib"
export LOGIN_PASSWORD="set-the-local-lab-password"
export DC="docker compose -f deploy/docker-compose.yml"
$DC up -d --build
$DC exec -T db psql -U musiwatch -d musiwatch < api/db/seed_300k.sql
$DC exec -T db psql -U musiwatch -d musiwatch < api/db/explain_one_day.sql
export TOKEN=$(bash scripts/login.sh)
BASE_URL=https://localhost:8443 k6 run -e OUT=e1.json loadtest/summary.js

# E2: index added, N+1 endpoint unchanged
$DC exec -T db psql -U musiwatch -d musiwatch < api/db/e2_create_index.sql
$DC exec -T db psql -U musiwatch -d musiwatch < api/db/explain_one_day.sql
export TOKEN=$(bash scripts/login.sh)
BASE_URL=https://localhost:8443 k6 run -e OUT=e2.json loadtest/summary.js

# E3: switch to single GROUP BY query
SUMMARY_MODE=groupby $DC up -d --force-recreate api
export TOKEN=$(bash scripts/login.sh)
BASE_URL=https://localhost:8443 k6 run -e OUT=e3.json loadtest/summary.js

# Record CPU during each run with:
docker stats --no-stream
