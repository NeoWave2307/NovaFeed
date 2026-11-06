
import ollama
import time

MODEL = "qwen3:4b"

print("Connecting to local Qwen3...")
start = time.time()

try:
    response = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an AI technology news analyst. "
                    "Be accurate, concise and never invent facts."
                )
            },
            {
                "role": "user",
                "content": """
                Summarize this news in 3 paragraphs.

                A research team has introduced a new small language
                model designed to run on consumer hardware. The model
                aims to reduce inference costs and make AI applications
                more accessible to developers.

                Explain what happened, why it matters, and its
                implications for developers.
                """
            }
        ],
        options={
            "temperature": 0.2,
            "num_ctx": 4096,
            "num_predict": 1200
        }
    )

    elapsed = time.time() - start

    print("\n--- QWEN3 RESPONSE ---")
    print(response["message"]["content"])

    print("\n--- GENERATION DETAILS ---")
    print("Done:", response.get("done"))
    print("Done reason:", response.get("done_reason"))
    print("Tokens generated:", response.get("eval_count"))

except Exception as e:
    print("\nLocal AI connection failed:")
    print(e)
