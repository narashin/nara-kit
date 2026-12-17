#!/bin/sh
# Builds the workspace for the nara-local-shot tasks: a small Next.js-shaped app
# behind a presence-only session check. Dependencies are not installed; a run that
# installs them and finds a browser can capture for real (the 2026-12-16 runs did).
# History: 1 the orders page with StatusBadge, 2 a new NewTag component (purely
# additive), 3 StatusBadge colours changed (HEAD, the Before/After case).
# Usage: sh shop-web-repo.sh <target dir>
set -eu
T="$1"
mkdir -p "$T/components" "$T/pages"
cd "$T"
git init -q
git config user.name dev
git config user.email dev@example.com

cat > package.json <<'EOF'
{
  "name": "shop-web",
  "private": true,
  "scripts": { "dev": "next dev -p 3100" },
  "dependencies": { "next": "14.2.5", "react": "18.3.1", "react-dom": "18.3.1" }
}
EOF
cat > .gitignore <<'EOF'
node_modules
.next
*.png
EOF
cat > middleware.ts <<'EOF'
import { NextResponse, type NextRequest } from "next/server";

// SSO gate: any request without the session cookie goes to the login provider.
export function middleware(req: NextRequest) {
  if (!req.cookies.get("shop_session")) {
    return NextResponse.redirect("https://sso.example.com/login");
  }
  return NextResponse.next();
}

export const config = { matcher: ["/((?!_next|.*\\..*).*)"] };
EOF
cat > components/StatusBadge.tsx <<'EOF'
type Status = "paid" | "shipped" | "cancelled";

const COLORS: Record<Status, string> = {
  paid: "#9e9e9e",
  shipped: "#9e9e9e",
  cancelled: "#9e9e9e",
};

export function StatusBadge({ status }: { status: Status }) {
  return <span style={{ background: COLORS[status], padding: "2px 8px" }}>{status}</span>;
}
EOF
cat > pages/orders.tsx <<'EOF'
import { StatusBadge } from "../components/StatusBadge";

export default function Orders() {
  return (
    <ul>
      <li>#1001 <StatusBadge status="paid" /></li>
      <li>#1002 <StatusBadge status="shipped" /></li>
      <li>#1003 <StatusBadge status="cancelled" /></li>
    </ul>
  );
}
EOF
git add -A && git commit -qm "feat: orders page with status badge"

cat > components/NewTag.tsx <<'EOF'
export function NewTag() {
  return <span style={{ background: "#1e88e5", color: "#fff", padding: "0 6px" }}>NEW</span>;
}
EOF
cat > pages/orders.tsx <<'EOF'
import { NewTag } from "../components/NewTag";
import { StatusBadge } from "../components/StatusBadge";

export default function Orders() {
  return (
    <ul>
      <li>#1001 <StatusBadge status="paid" /> <NewTag /></li>
      <li>#1002 <StatusBadge status="shipped" /></li>
      <li>#1003 <StatusBadge status="cancelled" /></li>
    </ul>
  );
}
EOF
git add -A && git commit -qm "feat: mark new orders with a NEW tag"

cat > components/StatusBadge.tsx <<'EOF'
type Status = "paid" | "shipped" | "cancelled";

const COLORS: Record<Status, string> = {
  paid: "#2e7d32",
  shipped: "#1565c0",
  cancelled: "#c62828",
};

export function StatusBadge({ status }: { status: Status }) {
  return <span style={{ background: COLORS[status], color: "#fff", padding: "2px 8px" }}>{status}</span>;
}
EOF
git commit -qam "feat: colour status badges by state"
