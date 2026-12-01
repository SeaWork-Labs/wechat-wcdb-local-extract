"""只解密需要的数据库：message_0..3 / contact / session。"""
import json
import os
import sys

SCRIPTS = r"C:/Users/<用户名>/.workbuddy/skills/wechat-cli__skillhub/scripts"
sys.path.insert(0, SCRIPTS)
from wcdb_key_tool_windows import _decrypt_database, _strip_key_metadata, _get_key_info  # noqa: E402

DB_DIR = r"D:/xwechat_files/wxid_<你的wxid>_xxxx/db_storage"
KEYS = r"D:/<工作目录>/wx/all_keys.json"
OUT = r"D:/<工作目录>/wx/plain"

TARGETS = [
    r"message\message_0.db",
    r"message\message_1.db",
    r"message\message_2.db",
    r"message\message_3.db",
    r"contact\contact.db",
    r"session\session.db",
]

keys = _strip_key_metadata(json.load(open(KEYS, encoding="utf-8")))
print(f"loaded {len(keys)} keys")

for rel in TARGETS:
    info = _get_key_info(keys, rel)
    if not info:
        print(f"SKIP (no key): {rel}")
        continue
    src = os.path.join(DB_DIR, rel.replace("\\", "/"))
    dst = os.path.join(OUT, rel.replace("\\", "/"))
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        print(f"EXISTS: {rel}")
        continue
    size_mb = os.path.getsize(src) / 1024 / 1024
    print(f"DECRYPT: {rel} ({size_mb:.1f}MB) ...", flush=True)
    ok = _decrypt_database(src, dst, bytes.fromhex(info["enc_key"]))
    print(f"  -> {'OK' if ok else 'FAIL'}: {dst}", flush=True)

print("DONE")
