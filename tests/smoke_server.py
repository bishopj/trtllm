import argparse

import httpx


def main():
    parser = argparse.ArgumentParser(description="Smoke-test an already running inference server.")
    parser.add_argument("--base-url", default="http://localhost:9001")
    parser.add_argument(
        "--confirm-live-inference",
        action="store_true",
        help="Confirm that this test may submit a generation request.",
    )
    args = parser.parse_args()
    if not args.confirm_live_inference:
        parser.error("--confirm-live-inference is required to send a generation request")

    with httpx.Client(base_url=args.base_url, timeout=400) as client:
        health = client.get("/")
        health.raise_for_status()
        if health.json().get("status") != "running":
            raise RuntimeError("Server did not report running status")

        for template, enable_thinking, reasoning_effort in (
            ("chromix", True, "low"),
            ("qwen", False, "none"),
        ):
            response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "user", "content": "Reply with the word OK"}
                    ],
                    "template": template,
                    "max_tokens": 64,
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "repetition_penalty": 1.1,
                    "enable_thinking": enable_thinking,
                    "reasoning_effort": reasoning_effort,
                },
            )
            response.raise_for_status()
            choices = response.json()["choices"]
            if not choices or not isinstance(choices[0]["message"]["content"], str):
                raise RuntimeError(
                    f"Server returned an invalid completion for template {template!r}"
                )
            if not choices[0]["message"]["content"].strip():
                raise RuntimeError(
                    f"Server returned an empty completion for template {template!r}"
                )
    print("Server health and live inference smoke test passed for both templates")


if __name__ == "__main__":
    main()
