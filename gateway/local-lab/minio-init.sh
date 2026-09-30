#!/usr/bin/env bash
# OCULAR Local Lab — one-shot MinIO bootstrap (idempotent; safe to re-run).
#
#   * private bucket for DICOM originals (no anonymous access), versioning on
#     (an accidental overwrite/delete never loses the original bytes);
#   * a least-privilege user for the Gateway: Get/Put objects + ListBucket
#     (ListBucket makes a missing key answer 404 instead of 403). No delete.
#
# Credentials come from the environment (docker-compose.yml → .env). They are
# local-only placeholders and are never printed.
set -euo pipefail

: "${MINIO_ROOT_USER:?}" "${MINIO_ROOT_PASSWORD:?}" "${S3_BUCKET:?}"
: "${S3_ACCESS_KEY_ID:?}" "${S3_SECRET_ACCESS_KEY:?}"
ENDPOINT="${MINIO_ENDPOINT:-http://minio:9000}"
POLICY="ocular-gateway-originals"
export MC_CONFIG_DIR=/tmp/mc

for attempt in $(seq 1 30); do
  if mc alias set lab "$ENDPOINT" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1; then
    break
  fi
  [ "$attempt" -eq 30 ] && { echo "minio-init: MinIO not reachable" >&2; exit 1; }
  sleep 1
done

mc mb --ignore-existing "lab/$S3_BUCKET"
mc anonymous set none "lab/$S3_BUCKET"
mc version enable "lab/$S3_BUCKET"

cat > /tmp/policy.json <<JSON
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
     "Resource": ["arn:aws:s3:::${S3_BUCKET}"]},
    {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"],
     "Resource": ["arn:aws:s3:::${S3_BUCKET}/*"]}
  ]
}
JSON

mc admin user add lab "$S3_ACCESS_KEY_ID" "$S3_SECRET_ACCESS_KEY" >/dev/null
mc admin policy create lab "$POLICY" /tmp/policy.json >/dev/null
mc admin policy attach lab "$POLICY" --user "$S3_ACCESS_KEY_ID" >/dev/null 2>&1 || true
rm -f /tmp/policy.json

echo "minio-init: bucket '$S3_BUCKET' ready (private, versioned); gateway user has Get/Put/List only."
