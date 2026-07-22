import os
import time

from cerebras.cloud.sdk import Cerebras
from dotenv import load_dotenv

load_dotenv()

_cerebras_client: Cerebras | None = None


def _get_client() -> Cerebras:
    global _cerebras_client
    if _cerebras_client is None:
        _cerebras_client = Cerebras(api_key=os.getenv("CEREBRAS_API_KEY"))
    return _cerebras_client


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------
def build_prompt(question: str, retrieved_chunks: list[dict]) -> str:
    """Construct a grounded RAG prompt with source-labelled context chunks."""
    context_parts = []
    for i, chunk in enumerate(retrieved_chunks, start=1):
        label = f"[{chunk['filename']}, p.{chunk['page_number']}]"
        context_parts.append(f"{i}. {label}\n{chunk['content']}")

    context = "\n\n".join(context_parts)

    return (
        "You are a research assistant. Answer the user's question using ONLY "
        "the context excerpts provided below. Do not use any outside knowledge.\n\n"

        "If the context does not contain enough information, respond exactly with:\n"
        "\"I don't have enough information in the uploaded documents.\"\n\n"

        "Formatting Rules:\n"
        "- Use clear section headings.\n"
        "- Put every heading on a new line.\n"
        "- Leave one blank line between sections.\n"
        "- Use bullet points whenever possible.\n"
        "- Never return one long paragraph.\n"
        "- Keep comparisons in a structured format.\n\n"

        f"CONTEXT:\n{context}\n\n"

        f"QUESTION:\n{question}\n\n"

        "ANSWER:"
    )


# ---------------------------------------------------------------------------
# Cerebras call with 429 retry
# ---------------------------------------------------------------------------
def call_cerebras(prompt: str, max_retries: int = 3) -> str:
    """Call Cerebras Cloud API (non-streaming). Retries on 429 with backoff."""
    client = _get_client()

    print("\n--- [CEREBRAS CALL] FULL PROMPT SENT ---")
    print(prompt)
    print("----------------------------------------\n")

    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="gemma-4-31b",
                max_completion_tokens=4096,
                temperature=0.2,
                top_p=1,
                stream=False,
                reasoning_effort="medium",
            )
            ans = response.choices[0].message.content or ""
            print("\n--- [CEREBRAS CALL] RAW RESPONSE ---")
            print(ans)
            print("------------------------------------\n")
            return ans
        except Exception as e:
            err_str = str(e).lower()
            if "429" in err_str or "rate limit" in err_str:
                wait = 15 * (attempt + 1)
                time.sleep(wait)
                continue
            raise

    raise RuntimeError("Cerebras rate limit exceeded after retries. Try again in a minute.")


def call_cerebras_stream(prompt: str):
    """Call Cerebras Cloud API (streaming). Yields text deltas."""
    client = _get_client()

    print("\n--- [CEREBRAS STREAM] FULL PROMPT SENT ---")
    print(prompt)
    print("------------------------------------------\n")

    # Increased max_completion_tokens from 1024 to 4096 to prevent reasoning truncation
    stream = client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="gemma-4-31b",
        max_completion_tokens=4096,
        temperature=0.2,
        top_p=1,
        stream=True,
        reasoning_effort="medium",
    )
    
    print("\n--- [CEREBRAS STREAM] RAW RESPONSE STREAMING START ---")
    for chunk in stream:
        content = chunk.choices[0].delta.content
        if content is not None:
            # Print to backend console so we can see the raw chunk
            print(content, end="", flush=True)
            yield content
    print("\n--- [CEREBRAS STREAM] RAW RESPONSE STREAMING END ---\n")

