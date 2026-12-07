#!/usr/bin/env bash
# One-time GCP infrastructure for the CLM app. Safe to re-run (existing resources are kept).
#
#   PROJECT_ID=my-project REGION=europe-west2 ./deploy/setup-gcp.sh
#
# Creates: Artifact Registry repo, Cloud SQL (Postgres 16), private GCS bucket for documents,
# runtime + deployer service accounts, and Secret Manager secrets.
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-europe-west2}"          # London
REPO="${REPO:-clm}"
SQL_INSTANCE="${SQL_INSTANCE:-clm-db}"
SQL_TIER="${SQL_TIER:-db-custom-1-3840}"   # 1 vCPU / 3.75 GB; raise for production
BUCKET="${BUCKET:-${PROJECT_ID}-clm-documents}"
API_SA="clm-api@${PROJECT_ID}.iam.gserviceaccount.com"
DEPLOY_SA="clm-deployer@${PROJECT_ID}.iam.gserviceaccount.com"
WEB_SA="clm-web@${PROJECT_ID}.iam.gserviceaccount.com"   # nginx front end: needs no roles

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
exists() { "$@" >/dev/null 2>&1; }

gcloud config set project "$PROJECT_ID" >/dev/null

say "Enabling APIs"
gcloud services enable run.googleapis.com sqladmin.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com secretmanager.googleapis.com cloudscheduler.googleapis.com \
  storage.googleapis.com iam.googleapis.com

say "Artifact Registry repo '$REPO'"
exists gcloud artifacts repositories describe "$REPO" --location "$REGION" || \
  gcloud artifacts repositories create "$REPO" --repository-format=docker --location "$REGION"

say "Cloud SQL instance '$SQL_INSTANCE' (takes ~10 min the first time)"
if ! exists gcloud sql instances describe "$SQL_INSTANCE"; then
  gcloud sql instances create "$SQL_INSTANCE" --database-version=POSTGRES_16 --edition=ENTERPRISE \
    --tier="$SQL_TIER" --region="$REGION" --storage-auto-increase --backup-start-time=02:00 \
    --availability-type=zonal   # use 'regional' for production HA
fi
exists gcloud sql databases describe clm --instance "$SQL_INSTANCE" || \
  gcloud sql databases create clm --instance "$SQL_INSTANCE"
SQL_CONN="$(gcloud sql instances describe "$SQL_INSTANCE" --format='value(connectionName)')"

say "Document bucket gs://$BUCKET (private, versioned)"
if ! exists gcloud storage buckets describe "gs://$BUCKET"; then
  gcloud storage buckets create "gs://$BUCKET" --location="$REGION" \
    --uniform-bucket-level-access --public-access-prevention
  gcloud storage buckets update "gs://$BUCKET" --versioning
fi

say "Service accounts"
exists gcloud iam service-accounts describe "$API_SA" || \
  gcloud iam service-accounts create clm-api --display-name="CLM API runtime"
exists gcloud iam service-accounts describe "$WEB_SA" || \
  gcloud iam service-accounts create clm-web --display-name="CLM web front end"
exists gcloud iam service-accounts describe "$DEPLOY_SA" || \
  gcloud iam service-accounts create clm-deployer --display-name="CLM Cloud Build deployer"

gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$API_SA" \
  --role=roles/cloudsql.client --condition=None >/dev/null
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$API_SA" \
  --role=roles/storage.objectAdmin >/dev/null
for role in roles/run.admin roles/artifactregistry.writer roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$DEPLOY_SA" \
    --role="$role" --condition=None >/dev/null
done
for sa in "$API_SA" "$WEB_SA"; do
  gcloud iam service-accounts add-iam-policy-binding "$sa" --member="serviceAccount:$DEPLOY_SA" \
    --role=roles/iam.serviceAccountUser >/dev/null
done

say "Secrets"
put_secret() {  # name value — creates the secret once; never overwrites an existing value
  if ! exists gcloud secrets describe "$1"; then
    printf '%s' "$2" | gcloud secrets create "$1" --replication-policy=automatic --data-file=-
  fi
  gcloud secrets add-iam-policy-binding "$1" --member="serviceAccount:$API_SA" \
    --role=roles/secretmanager.secretAccessor >/dev/null
}
rand() { openssl rand -hex 32; }

if ! exists gcloud secrets describe clm-database-url; then
  DB_PASS="$(rand)"
  if exists gcloud sql users describe clm --instance "$SQL_INSTANCE"; then
    gcloud sql users set-password clm --instance "$SQL_INSTANCE" --password "$DB_PASS"
  else
    gcloud sql users create clm --instance "$SQL_INSTANCE" --password "$DB_PASS"
  fi
  put_secret clm-database-url "postgresql+psycopg://clm:${DB_PASS}@/clm?host=/cloudsql/${SQL_CONN}"
else
  put_secret clm-database-url ""
fi
put_secret clm-jwt-secret "$(rand)"
put_secret clm-esign-webhook-secret "$(rand)"
put_secret clm-job-token "$(rand)"
put_secret clm-admin-password "$(openssl rand -base64 18)"

cat <<DONE

Infrastructure ready. Deploy with:

  gcloud builds submit --region=$REGION --config=deploy/cloudbuild.yaml \\
    --service-account=projects/$PROJECT_ID/serviceAccounts/$DEPLOY_SA \\
    --substitutions=_REGION=$REGION,_REPO=$REPO,_SQL_CONN=$SQL_CONN,_BUCKET=$BUCKET,_API_SA=$API_SA,_WEB_SA=$WEB_SA

Then run:  PROJECT_ID=$PROJECT_ID REGION=$REGION ADMIN_EMAIL=you@company.com ./deploy/post-deploy.sh
DONE
