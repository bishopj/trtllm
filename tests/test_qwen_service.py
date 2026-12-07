from qwen_service import QwenService


def main():

    svc = QwenService(
        "/workspace/trtllm/configs/qwen38.yaml"
    )

    reply = svc.generate(
        "Write a paragraph explaining why NVFP4 is useful."
    )

    print()
    print(reply)


if __name__ == "__main__":
    main()
