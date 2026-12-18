#!/bin/bash
# Publishes frontend/ to the Amplify app of the stack named in STACK_NAME.
# config.js is written here from the stack's outputs, so the site's settings
# are never kept in the repository.
set -euo pipefail

output() {
  aws cloudformation describe-stacks --region "$STACK_REGION" --stack-name "$STACK_NAME" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

API_URL=$(output ApiUrl)
CLIENT_ID=$(output UserPoolClientId)
APP_ID=$(output WebAppId)

printf 'window.ONWARD = {"apiUrl": "%s", "region": "%s", "clientId": "%s"};\n' \
  "$API_URL" "$STACK_REGION" "$CLIENT_ID" > frontend/config.js
(cd frontend && zip -qr ../site.zip .)

read -r JOB_ID UPLOAD_URL < <(aws amplify create-deployment --region "$STACK_REGION" \
  --app-id "$APP_ID" --branch-name main --query '[jobId,zipUploadUrl]' --output text)
curl --fail --silent --show-error -X PUT -H "Content-Type: application/zip" \
  --upload-file site.zip "$UPLOAD_URL"
aws amplify start-deployment --region "$STACK_REGION" --app-id "$APP_ID" \
  --branch-name main --job-id "$JOB_ID" > /dev/null

for _ in $(seq 1 60); do
  STATUS=$(aws amplify get-job --region "$STACK_REGION" --app-id "$APP_ID" \
    --branch-name main --job-id "$JOB_ID" --query job.summary.status --output text)
  echo "deployment $JOB_ID: $STATUS"
  case "$STATUS" in
    SUCCEED) exit 0 ;;
    FAILED|CANCELLED) exit 1 ;;
  esac
  sleep 5
done
echo "deployment did not finish in time" >&2
exit 1
