#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lab9/common.sh"

aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || { echo "!! Chưa có bucket. Chạy edge-setup.sh."; exit 1; }

# HTML luôn kiểm tra lại; CSS/JS lưu đệm 5 phút (không có tên băm nên không nên lưu lâu).
aws s3 sync "$ROOT/frontend/" "s3://$BUCKET/" --delete --exclude "*.html" \
  --cache-control "max-age=300"
aws s3 sync "$ROOT/frontend/" "s3://$BUCKET/" --exclude "*" --include "*.html" \
  --cache-control "no-cache"

DIST="$(dist_id)"
if [ -n "$DIST" ]; then
  echo ">> Làm mới bộ nhớ đệm CloudFront"
  aws cloudfront create-invalidation --distribution-id "$DIST" \
    --paths /index.html /app.js /styles.css >/dev/null
fi
echo "Đã triển khai giao diện."