# -*- coding: utf-8 -*-
"""
Automated One-Step Cloudflare Worker + D1 SQL Provisioner for Tawbah Website Analytics.
Usage: python deploy_cloudflare.py <CLOUDFLARE_API_TOKEN> <ADMIN_SECRET>
"""
import json
import os
import secrets
import sys
import urllib.error
import urllib.request

CF_TOKEN = sys.argv[1]
ADMIN_SECRET = sys.argv[2] if len(sys.argv) > 2 else f"TawbahAdmin-{secrets.token_hex(6)}"
SCRIPT_NAME = "tawbah-analytics-api"
DB_NAME = "tawbah-analytics-db"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))


def cf_api(path, method="GET", body=None, content_type="application/json"):
    headers = {
        "Authorization": f"Bearer {CF_TOKEN}",
        "User-Agent": "TawbahCloudflareDeployer/1.0",
    }
    data = None
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        else:
            data = body
            headers["Content-Type"] = content_type
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


# 1. Discover Account ID
accts = cf_api("/accounts?per_page=5")["result"]
if not accts:
    raise SystemExit("No Cloudflare account accessible with this token.")
account_id = accts[0]["id"]
print(f"Account ID: {account_id} ({accts[0].get('name')})")

# 2. Ensure workers.dev subdomain exists
sub_info = None
try:
    sub_info = cf_api(f"/accounts/{account_id}/workers/subdomain")["result"]
except urllib.error.HTTPError:
    sub_name = f"tawbah-{account_id[:8]}"
    sub_info = cf_api(f"/accounts/{account_id}/workers/subdomain", method="PUT", body={"subdomain": sub_name})["result"]
subdomain = sub_info["subdomain"]
print(f"Workers subdomain: {subdomain}.workers.dev")

# 3. Find or Create D1 Database
dbs = cf_api(f"/accounts/{account_id}/d1/database")["result"]
db_obj = next((d for d in dbs if d.get("name") == DB_NAME), None)
if not db_obj:
    db_obj = cf_api(f"/accounts/{account_id}/d1/database", method="POST", body={"name": DB_NAME})["result"]
    print(f"Created D1 Database: {db_obj['uuid']}")
else:
    print(f"Using existing D1 Database: {db_obj['uuid']}")
db_uuid = db_obj["uuid"]

# 4. Initialize Schema in D1
with open(os.path.join(BASE_DIR, "schema.sql"), "r", encoding="utf-8") as sf:
    sql_raw = sf.read()
for stmt in [s.strip() for s in sql_raw.split(";") if s.strip()]:
    cf_api(f"/accounts/{account_id}/d1/database/{db_uuid}/query", method="POST", body={"sql": stmt + ";"})
print("Initialized D1 SQL schema successfully.")

# 5. Upload ES Module Worker with D1 Binding + Admin Secret + Privacy Salt
with open(os.path.join(BASE_DIR, "src", "worker.js"), "rb") as wf:
    worker_code = wf.read()

boundary = f"----TawbahCFBoundary{secrets.token_hex(8)}"
metadata = {
    "main_module": "worker.js",
    "compatibility_date": "2025-01-01",
    "bindings": [
        {"type": "d1", "name": "DB", "id": db_uuid},
        {"type": "secret_text", "name": "ADMIN_SECRET", "text": ADMIN_SECRET},
        {"type": "secret_text", "name": "PRIVACY_SALT", "text": f"tawbah-salt-{account_id[:12]}"},
    ],
}

parts = []
parts.append(
    f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"\r\nContent-Type: application/json\r\n\r\n{json.dumps(metadata)}\r\n'.encode("utf-8")
)
parts.append(
    f'--{boundary}\r\nContent-Disposition: form-data; name="worker.js"; filename="worker.js"\r\nContent-Type: application/javascript+module\r\n\r\n'.encode("utf-8")
    + worker_code
    + b"\r\n"
)
parts.append(f"--{boundary}--\r\n".encode("utf-8"))
multipart_body = b"".join(parts)

cf_api(
    f"/accounts/{account_id}/workers/scripts/{SCRIPT_NAME}",
    method="PUT",
    body=multipart_body,
    content_type=f"multipart/form-data; boundary={boundary}",
)

# 6. Enable workers.dev subdomain route for this Worker
cf_api(
    f"/accounts/{account_id}/workers/scripts/{SCRIPT_NAME}/subdomain",
    method="POST",
    body={"enabled": True},
)

worker_url = f"https://{SCRIPT_NAME}.{subdomain}.workers.dev"
print(f"Deployed Worker URL: {worker_url}")

# 7. Update frontend config.js & wrangler.toml
cfg_js = f"""window.TAWBAH_CONFIG = {{
  apiBaseUrl: "{worker_url}",
  version: "1.4.0",
  githubRepo: "saeedali33/Tawbah"
}};
"""
with open(os.path.join(REPO_ROOT, "config.js"), "w", encoding="utf-8") as cf:
    cf.write(cfg_js)

with open(os.path.join(BASE_DIR, "wrangler.toml"), "r", encoding="utf-8") as tf:
    toml_txt = tf.read()
toml_txt = toml_txt.replace("REPLACE_AUTOMATICALLY_BY_DEPLOY_SCRIPT", db_uuid)
with open(os.path.join(BASE_DIR, "wrangler.toml"), "w", encoding="utf-8") as tf:
    tf.write(toml_txt)

print("Updated config.js and wrangler.toml!")
