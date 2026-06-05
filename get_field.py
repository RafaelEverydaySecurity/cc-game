import sys, json

field = sys.argv[1]
filename = sys.argv[2] if len(sys.argv) > 2 else None

if filename:
    with open(filename, encoding="utf-8") as f:
        data = json.load(f)
else:
    raw = sys.stdin.buffer.read()
    data = json.loads(raw.decode("utf-8-sig", errors="replace"))

print(data.get(field, "not found"))
