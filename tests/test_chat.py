import requests

r = requests.post(
    "http://localhost:9001/v1/chat/completions",
    json={
        "messages": [
            {
                "role": "user",
                "content": "Why is NVFP4 useful?"
            }
        ]
    }
)

print(r.json())
