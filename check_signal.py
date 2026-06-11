"""
Check whether a named signal is present in the 'signals' list of a JSON response.

Usage: python check_signal.py FILE SIGNAL

Prints YES or NO.

Example:
  python check_signal.py body8c_t4_resp.json behavioral_deviation
"""
import json, sys

data = json.load(open(sys.argv[1], encoding="utf-8-sig"))
signal = sys.argv[2]
signals = data.get("signals", [])
print("YES" if signal in signals else "NO")
