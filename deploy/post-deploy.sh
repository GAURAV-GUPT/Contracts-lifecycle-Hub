#!/usr/bin/env bash
# Run once after the first deploy: creates the first admin user and the daily Cloud Scheduler job.
#
#   PROJECT_ID=my-project REGION=europe-west2 ADMIN_EMAIL=you@company.com ./deploy/post-deploy.sh
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
: "${ADMIN_EMAIL:?Set ADMIN_EMAIL}"
REGION="${REGION:-europe-west2}"
REPO="${REPO:-clm}"
SQL_INSTANCE="${SQL_INSTANCE:-clm-db}"
API_SA="clm-api@${PROJECT_ID}.iam.gserviceaccount.com"
SQL_CONN="$(gcloud sql instances describe "$SQL_INSTANCE" --project "$PROJECT_ID" --format='value(connectionName)')"
IMAGE="$(gcloud run services describe clm-api --region "$REGION" --project "$PROJECT_ID" \
  --format='value(spec.template.spec.containers[0].image)')"
API_URL="$(gcloud run services describe clm-api --region "$REGION" --project "$PROJECT_ID" --format='value(status.url)')"

echo "==> Creating first admin $ADMIN_EMAIL (password is in secret 'clm-admin-password')"
gcloud run jobs deploy clm-seed-admin --project "$PROJECT_ID" --region "$REGION" --image "$IMAGE" \
  --service-account "$API_SA" --set-cloudsql-instances "$SQL_CONN" \
  --set-env-vars CLM_CREATE_TABLES_ON_STARTUP=false \
  --set-secrets CLM_DATABASE_URL=clm-database-url:latest,CLM_ADMIN_PASSWORD=clm-admin-password:latest \
  --command python --args="-m,app.seed,--admin-email,${ADMIN_EMAIL}" \
  --execute-now --wait

echo "==> Daily renewal/expiry job (06:00 Europe/London)"
TOKEN="$(gcloud secrets versions access latest --secret clm-job-token --project "$PROJECT_ID")"
ARGS=(--project "$PROJECT_ID" --location "$REGION" --schedule "0 6 * * *" --time-zone "Europe/London"
      --uri "${API_URL}/api/jobs/daily" --http-method POST --headers "X-Job-Token=${TOKEN}")
gcloud scheduler jobs create http clm-daily "${ARGS[@]}" 2>/dev/null || \
  gcloud scheduler jobs update http clm-daily "${ARGS[@]}"

WEB_URL="$(gcloud run services describe clm-web --region "$REGION" --project "$PROJECT_ID" --format='value(status.url)')"
cat <<DONE

Done. Open $WEB_URL and sign in as $ADMIN_EMAIL.
Admin password:  gcloud secrets versions access latest --secret clm-admin-password --project $PROJECT_ID
DONE
