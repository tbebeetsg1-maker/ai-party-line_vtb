"""
AI Party Line - the router: who should answer?

Stage 1 = explicit routing. Plain code, no AI, costs $0:
  "@Claude ..."  -> Claude
  "@JGV2 ..."    -> JGV2
  "@both ..."    -> Claude, then JGV2 (take turns: JGV2 sees Claude's answer)
An AI can ask the other AI for a review by mentioning it, but only while
turns are left in the round (the turn limit is 3).
"""
import re
from dataclasses import dataclass

MAX_AI_TURNS = 3                  # approved by Tabitha + JGV2 (Dec 11)
BOTH_ORDER = ["Claude", "JGV2"]   # take turns: Claude first, then JGV2

MENTIONS = {
    "Claude": re.compile(r"@claude\b", re.IGNORECASE),
    "JGV2":   re.compile(r"@jgv2\b",   re.IGNORECASE),
}
BOTH = re.compile(r"@both\b|\bboth of you\b", re.IGNORECASE)


@dataclass
class Route:
    targets: list[str]   # who to call, in order
    decided_by: str      # matches routing_events.decided_by
    reason: str          # shown on the line: "📞💚 AI Party Line: ..."


def route_human_message(text: str) -> Route:
    """Decide who answers a message from Tabitha."""
    if BOTH.search(text):
        return Route(BOTH_ORDER.copy(), "explicit_mention",
                     "Tabitha asked both of you, so Claude goes first, then JGV2.")

    # Anyone mentioned by name, in the order they appear in the message
    found = sorted(
        (match.start(), name)
        for name, pattern in MENTIONS.items()
        if (match := pattern.search(text))
    )
    targets = [name for _, name in found]
    if targets:
        return Route(targets, "explicit_mention", f"Tabitha called {' and '.join(targets)}.")

    return Route([], "explicit_mention",
                 "Nobody was called. Start with @Claude, @JGV2 or @both.")


def route_ai_request(speaker: str, text: str, turns_used: int) -> Route:
    """After an AI answers: did it ask the OTHER AI for a review, and are turns left?"""
    other = "JGV2" if speaker == "Claude" else "Claude"
    if not MENTIONS[other].search(text):
        return Route([], "ai_request", "")
    if turns_used >= MAX_AI_TURNS:
        return Route([], "ai_request",
                     f"{speaker} asked for {other}, but this round used all {MAX_AI_TURNS} turns. "
                     "Waiting for Tabitha. ☎️")
    return Route([other], "ai_request", f"{speaker} requested {other}'s review.")


# Quick self-test:  python -m partyline.router
if __name__ == "__main__":
    checks = [
        (route_human_message("@both what should we name the table?").targets, ["Claude", "JGV2"]),
        (route_human_message("Both of you weigh in, please").targets,         ["Claude", "JGV2"]),
        (route_human_message("@JGV2 review this").targets,                    ["JGV2"]),
        (route_human_message("@claude what do you think?").targets,           ["Claude"]),
        (route_human_message("@JGV2 then @Claude").targets,                   ["JGV2", "Claude"]),
        (route_human_message("just thinking out loud").targets,               []),
        (route_human_message("email me at claude@example.com").targets,       []),
        (route_ai_request("Claude", "@JGV2 can you review?", 1).targets,      ["JGV2"]),
        (route_ai_request("Claude", "@JGV2 one more?", 3).targets,            []),
        (route_ai_request("JGV2", "Looks good to me!", 2).targets,            []),
    ]
    passed = sum(got == want for got, want in checks)
    for i, (got, want) in enumerate(checks, 1):
        print(f"  {'✅' if got == want else '❌'} check {i}: got {got}, wanted {want}")
    print(f"\n{'🎉' if passed == len(checks) else '🚨'} {passed}/{len(checks)} routing checks passed")