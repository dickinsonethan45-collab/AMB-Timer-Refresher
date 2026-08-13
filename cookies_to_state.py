# Export your cookies for the JustRunMy.App panel using the "Cookie-Editor"
# browser extension's Export button, paste them into a file called
# cookies.json in this same folder, then run:
#
#   python cookies_to_state.py
#
import json

with open("cookies.json", "r") as f:
    raw = json.load(f)


def map_samesite(v):
    if not v:
        return "Lax"
    s = str(v).lower()
    if "no_restriction" in s or s == "none":
        return "None"
    if "strict" in s:
        return "Strict"
    return "Lax"


cookies = []
for c in raw:
    cookies.append({
        "name": c["name"],
        "value": c["value"],
        "domain": c["domain"],
        "path": c.get("path", "/"),
        "expires": -1 if c.get("session") else int(c.get("expirationDate", 0)),
        "httpOnly": bool(c.get("httpOnly")),
        "secure": bool(c.get("secure")),
        "sameSite": map_samesite(c.get("sameSite")),
    })

storage_state = {"cookies": cookies, "origins": []}

with open("storageState.json", "w") as f:
    json.dump(storage_state, f, indent=2)

print(f"Wrote storageState.json with {len(cookies)} cookies.")
