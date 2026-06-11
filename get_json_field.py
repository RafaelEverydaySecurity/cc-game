"""
Extract a (possibly nested) field from a JSON file.

Usage: python get_json_field.py FILE KEY [KEY ...]

Examples:
  python get_json_field.py resp.json transaction_id
  python get_json_field.py resp.json baseline transaction_count
"""
import json, sys

data = json.load(open(sys.argv[1], encoding="utf-8-sig"))
result = data
for key in sys.argv[2:]:
    result = result[key]
print(result)
