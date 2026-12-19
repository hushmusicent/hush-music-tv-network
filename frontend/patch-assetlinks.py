import os

content = """[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.hushmusictv.app",
    "sha256_cert_fingerprints": ["CE:BD:91:42:64:23:E5:D6:53:F1:E2:F4:F3:03:AD:52:C1:4E:A3:A5:FA:F7:85:94:66:BF:F3:9B:23:EB:75:33"]
  }
}]
"""

for base in ("/app/frontend/public/.well-known", "frontend/public/.well-known"):
    if os.path.isdir(os.path.dirname(base)) or base.startswith("/app"):
        os.makedirs(base, exist_ok=True)
        path = os.path.join(base, "assetlinks.json")
        with open(path, "w") as f:
            f.write(content)
        print("wrote", path)
        break

print("ASSETLINKS_FIX_OK")
