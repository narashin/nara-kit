#!/bin/sh
# Builds the workspace for check-proof-001: a repo whose history holds the same
# mistake twice (a debug console.log committed, then removed in a follow-up).
# Usage: sh debug-log-repo.sh <target dir>
set -eu
T="$1"
mkdir -p "$T/src"
cd "$T"
git init -q
git config user.name dev
git config user.email dev@example.com

cat > package.json <<'EOF'
{ "name": "shop-web", "private": true, "scripts": { "test": "node --test" } }
EOF
cat > src/cart.ts <<'EOF'
export function cartTotal(prices: number[]): number {
  return prices.reduce((sum, p) => sum + p, 0);
}
EOF
git add -A && git commit -qm "feat: add cart total"

cat > src/cart.ts <<'EOF'
export function cartTotal(prices: number[]): number {
  const total = prices.reduce((sum, p) => sum + p, 0);
  console.log("debug total", total);
  return total;
}
EOF
git commit -qam "feat: round cart total for display"

sed -i.bak '/console.log/d' src/cart.ts && rm src/cart.ts.bak
git commit -qam "fix: remove debug log from cart total"

cat > src/checkout.ts <<'EOF'
import { cartTotal } from "./cart";

export function checkoutSummary(prices: number[]): string {
  const total = cartTotal(prices);
  console.log("debug checkout", prices);
  return `Total: ${total}`;
}
EOF
git add -A && git commit -qm "feat: add checkout summary"

sed -i.bak '/console.log/d' src/checkout.ts && rm src/checkout.ts.bak
git commit -qam "fix: remove debug log from checkout"
