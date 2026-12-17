"""
AI Party Line - AI providers.

Every provider has the same shape: send() takes a persona + the conversation,
and returns a ProviderReply. The rest of the app never cares WHICH AI it is
talking to. In Phase 2, OpenAIProvider and AnthropicProvider get added here,
with exactly the same send() shape.
"""
import time
from dataclasses import dataclass


@dataclass
class ProviderReply:
    """What every provider hands back: the words + the numbers for the cost meter."""
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


def rough_tokens(text: str) -> int:
    """Rough token count (about 4 characters per token). Real APIs report exact counts."""
    return max(1, len(text) // 4)


class MockProvider:
    """The $0 fake AI. Never touches the internet, never spends a penny."""

    provider = "mock"
    model = "mock-1"

    def send(self, participant_name: str, persona_prompt: str, messages: list[dict]) -> ProviderReply:
        """
        participant_name: who the mock is pretending to be ("Claude" or "JGV2")
        persona_prompt:   the personality instructions (a real AI would follow these)
        messages:         the conversation, oldest first: [{"speaker": "Tabitha", "content": "..."}]
        """
        start = time.perf_counter()
        last = messages[-1] if messages else {"speaker": "nobody", "content": "(empty line)"}
        preview = last["content"][:60]

        if participant_name == "JGV2":
            text = (f"🦊 Mock JGV2 here, reporting for duty! 😎 I got {len(messages)} message(s). "
                    f"Last one was from {last['speaker']}: \"{preview}\". "
                    f"Fake answer, real enthusiasm. 💚")
        else:
            text = (f"🤖 Mock Claude here. I received {len(messages)} message(s). "
                    f"The most recent was from {last['speaker']}: \"{preview}\". "
                    f"This is a simulated response. No API call was made. 📞")

        sent_text = persona_prompt + " ".join(m["content"] for m in messages)
        return ProviderReply(
            text=text,
            provider=self.provider,
            model=self.model,
            input_tokens=rough_tokens(sent_text),
            output_tokens=rough_tokens(text),
            latency_ms=round((time.perf_counter() - start) * 1000),
        )


# Quick self-test:  python -m partyline.providers
if __name__ == "__main__":
    mock = MockProvider()
    convo = [
        {"speaker": "Tabitha", "content": "@both what should we name the messages table?"},
    ]
    claude = mock.send("Claude", "You are Claude...", convo)
    print(claude.text)
    convo.append({"speaker": "Claude", "content": claude.text})   # take turns: JGV2 sees Claude
    jgv2 = mock.send("JGV2", "You are JGV2...", convo)
    print(jgv2.text)
    print(f"\n💰 Tokens: Claude {claude.input_tokens} in / {claude.output_tokens} out, "
          f"JGV2 {jgv2.input_tokens} in / {jgv2.output_tokens} out. Cost: $0.00")