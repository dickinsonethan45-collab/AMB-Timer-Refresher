import base64

with open("storageState.json", "r") as f:
    data = f.read()

b64 = base64.b64encode(data.encode("utf-8")).decode("utf-8")

with open("storageState.b64.txt", "w") as f:
    f.write(b64)

print("Wrote storageState.b64.txt — copy its contents into STORAGE_STATE_B64 on Railway.")
