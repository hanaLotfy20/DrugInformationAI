import requests

URL = "http://localhost:11434"
try:
    print("الموديلات المثبتة:")
    for m in requests.get(URL + "/api/tags", timeout=10).json().get("models", []):
        print("  -", m["name"])
    print("\nالموديلات الشغالة دلوقتي:")
    for m in requests.get(URL + "/api/ps", timeout=10).json().get("models", []):
        print("  -", m["name"], "| VRAM:", round(m.get("size_vram", 0) / 1e9, 1), "GB")
except Exception as e:  # noqa: BLE001
    raise SystemExit(f"Ollama مش شغال: {e}")

for opts in ({"num_ctx": 2048}, {"num_ctx": 6144}):
    r = requests.post(URL + "/api/chat", timeout=300, json={
        "model": "gemma3:4b", "stream": False,
        "messages": [{"role": "user", "content": "say hi"}],
        "options": opts})
    print(f"\nnum_ctx={opts['num_ctx']} -> HTTP {r.status_code}")
    print(r.text[:400])