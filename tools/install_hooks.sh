#!/bin/sh
# Installs the pre-push check in this checkout. Run once per clone: git never copies hooks.
cd "$(dirname "$0")/.." || exit 1
hooks="$(git rev-parse --git-path hooks)" || exit 1
mkdir -p "$hooks"
printf '#!/bin/sh\nexec python3 tools/pre_push.py\n' > "$hooks/pre-push"
chmod +x "$hooks/pre-push"
echo "pre-push check installed in $hooks"
