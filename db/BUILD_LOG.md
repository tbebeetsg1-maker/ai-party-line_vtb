# 📞💚 AI Party Line — Build Log

Three participants. One conversation. No copy/paste middleware.

👩🏻‍💻 Product Owner · 🦊 JGV2 (ChatGPT) — architecture/UX review · 🤖 Claude — primary developer

## ⏱️ Time Tracking

Human build time only. AI work is tracked as API calls, tokens and cost, never hours.

| Date | Session time | Running total | API cost | Running cost |
|---|---|---|---|---|
| 2026-12-08 | 0h 07m | 0h 07m | $0.00 | $0.00 |
| 2026-12-09 | 0h 25m | 0h 32m | $0.00 | $0.00 |
| 2026-12-11 | 1h 00m | 1h 32m | $0.00 | $0.00 |

💰 Experiment budget: $0.00 of $5.00 spent

---

## Day 1 — 2026-12-08 · Phase 0: Define

- Wrote the design doc and asked Claude for a technical review before any code.
- Claude's review flagged: an AI-to-AI turn limit (infinite ping-pong could burn the budget), persona prompts (API models don't carry chat-app memory), cost tracking before the first API call, and a $0 mock provider for testing.

## Day 2 — 2026-12-09 · Phase 0: Define

- JGV2 reviewed Claude's review; the team aligned on the direction.
- New requirements: track time + cost from day 1, cute is a real design requirement 📞💚, and keep each AI's personality (no "Generic Assistant #47").
- Built a private build tracker (timer, tasks, cost log, $5 budget bar, decision log) with monthly themes and a PDF export for JGV2.

## Day 3 — 2026-12-11 · Phase 0 wrap-up + Phase 1 start

**Decisions locked**
- "Both of you weigh in" = take turns: Claude answers, then JGV2 responds having seen it.
- Persona prompts approved for JGV2 (warm, practical, a little sassy) and Claude (careful, serious robot energy).
- Turn limit of 3 and cheapest-tier models proposed, pending final confirmation.
- Court Reporter icon: 🖋️📜.

**Built**
- Repo with the Python `.gitignore` in the very first commit, so `.env` and the database can never be pushed.
- `.venv`, Flask, python-dotenv, `requirements.txt`, and a `.env.example` template with `USE_MOCK_PROVIDER=true` ($0 safety switch).
- 🖋️📜 **The Court Reporter** (SQLite): `participants`, `conversations`, and an append-only `messages` table. Triggers block every UPDATE and DELETE; mistakes are fixed with `correction` messages that point at the original.

**Tested**
- `db/test_oath.py` on a throwaway in-memory database: rewrite blocked ✅, delete blocked ✅, unknown participant blocked by the foreign key ✅.

**Lessons learned**
- SQLite foreign keys are **off by default**: `PRAGMA foreign_keys = ON` is needed on every connection.
- Multi-part emojis like 👩🏻‍💻 display as separate pieces in PowerShell but are stored correctly in UTF-8.

**Next:** finish the schema (`routing_events`, `api_calls`, `model_prices`), then the $0 mock provider.