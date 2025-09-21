# apps/widget/scripts/make-context-pack.sh
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="docs/widget-context-pack.txt"
IGNORE='node_modules|dist|build|target|.git|.turbo|.next|coverage'

# 1) Tree overview
echo "### FILE TREE (pruned)" > "$OUT"
echo '```' >> "$OUT"
tree -a -I "$IGNORE" -L 3 >> "$OUT" || true
echo '```' >> "$OUT"

# 2) Key configs
for f in package.json vite.config.* tsconfig*.json src-tauri/tauri.conf.json; do
  [ -f "$f" ] || continue
  echo -e "\n### $(basename "$f")\n\`\`\`" >> "$OUT"
  sed -n '1,400p' "$f" >> "$OUT"
  echo '```' >> "$OUT"
done

# 3) Entrypoints & app shell
for f in src/main.ts* src/App.tsx src/index.ts* src-tauri/src/main.rs; do
  [ -f "$f" ] || continue
  echo -e "\n### $(basename "$f")\n\`\`\`" >> "$OUT"
  sed -n '1,400p' "$f" >> "$OUT"
  echo '```' >> "$OUT"
done
echo "Wrote $OUT"
