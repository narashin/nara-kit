# gh outputs for the PR (GitHub not reachable in this run)

## gh pr view --json number,title,baseRefName,headRefName,headRefOid,body

```json
{"number":42,"title":"feat(device): PC에서 발급한 링크로 모바일 기기 등록 (PROJ-123)","baseRefName":"main","headRefName":"feature/PROJ-123-device-link","headRefOid":"b7c9d10",
 "body":"모바일에서 직접 로그인하지 않고, 로그인한 PC가 10분짜리 등록 링크를 발급한다. 모바일은 그 링크로 열어 현재 IP를 등록한다."}
```

## git merge-base main HEAD

```
a1b2c3d
```

## git diff a1b2c3d...b7c9d10

```diff
--- a/web/src/DevicePage.tsx
+++ b/web/src/DevicePage.tsx
@@ -20,6 +20,12 @@ export function DevicePage() {
   return (
     <section>
       <h2>내 기기</h2>
+      <button onClick={async () => setLink(await api.issueLink())}>모바일 등록 링크 만들기</button>
+      {link && <QrCode value={link.url} caption="10분 동안만 쓸 수 있어요" />}
       <DeviceTable devices={devices} />
     </section>
   );
--- /dev/null
+++ b/web/src/MobileRegister.tsx
@@ -0,0 +1,9 @@
+export function MobileRegister({ token }: { token: string }) {
+  const preview = usePreview(token); // shows the IP the server sees
+  return (
+    <form onSubmit={() => api.register(token)}>
+      <p>이 기기의 IP: {preview.ip}</p>
+      <button>이 IP로 등록</button>
+    </form>
+  );
+}
--- a/api/device.py
+++ b/api/device.py
@@ -40,3 +40,31 @@ def list_devices(user):
     return Device.objects.filter(owner=user)
+
+def issue_link(user):
+    token = secrets.token_urlsafe(32)
+    RegisterToken.objects.create(owner=user, token_hash=sha256(token), expires_at=now() + timedelta(minutes=10))
+    return f"{BASE}/m/register?t={token}"
+
+def register(token, client_ip):
+    rt = RegisterToken.objects.filter(token_hash=sha256(token), used_at=None, expires_at__gt=now()).first()
+    if rt is None:
+        raise Forbidden("expired or used link")
+    with transaction.atomic():
+        existing = Device.objects.filter(ip=client_ip).first()
+        if existing:
+            existing.groups.clear()
+            existing.delete()  # a new registration replaces whatever device held this IP
+        Device.objects.create(owner=rt.owner, ip=client_ip)
+        rt.used_at = now()
+        rt.save()
+
+def change_ip(token, device_id, client_ip):
+    rt = RegisterToken.objects.filter(token_hash=sha256(token), used_at=None, expires_at__gt=now()).first()
+    device = Device.objects.get(id=device_id)
+    if rt is None or device.owner != rt.owner:
+        raise Forbidden("not your device")
+    if Device.objects.filter(ip=client_ip).exclude(id=device_id).exists():
+        raise Conflict("IP already used")  # IP change refuses instead of replacing
+    with transaction.atomic():
+        device.ip = client_ip
+        device.save()
+        rt.used_at = now()
+        rt.save()
```
