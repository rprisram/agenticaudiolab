import httpx
import os

url = "https://ttsserver8001.share.zrok.io/mcp"
headers = {
    "X-API-Key": "12cb4a2bccdb3176e25804315865b100e9796c13396e5cc2b12e0e940a5fae49",
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream"
}
payload = {
    "jsonrpc": "2.0",
    "id": 0,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1.0"}
    }
}

try:
    print(f"Testing {url}...")
    with httpx.Client(follow_redirects=True, verify=False) as client:
        with client.stream("POST", url, json=payload, headers=headers) as r:
            if r.status_code == 200:
                print(f"✅ SUCCESS! Status: {r.status_code}")
                print(f"Session ID: {r.headers.get('mcp-session-id')}")
            else:
                print(f"❌ FAILED! Status: {r.status_code}")
                print(r.text)
except Exception as e:
    print(f"Error: {e}")

#Log:
#Testing https://ttsserver8001.share.zrok.io/mcp...#
#✅ SUCCESS! Status: 200
#Session ID: 4732246027414e20992b0cc3d408b769