# Phase 6 · Kiosk AI integration

Phase 6 updates the Raspberry Pi visitor assistant. No dashboard, database schema, staff permissions or OTP endpoint changes are required.

## What visitors see

The assistant answers public questions from the department guide and labels the source on screen. The voice reads the answer without the label. A visitor can ask where to pay fees, then ask “Which floor?” by voice or text. Switching to certificates changes the answer to the relevant office. Questions about an unpublished fee amount, deadline or staff phone number should receive an unavailable-information message.

Availability questions use the office status supplied by the kiosk. A question such as “When will she be back?” can follow a question about the HOD. A failed office lookup produces a retry message. Meeting requests open the check-in form and still require explicit submission.

Private results continue to use the separate verification panel. Common phone numbers, roll numbers, typed or spoken digit sequences, email addresses and individual academic requests are intercepted before public retrieval and history. The private panel calls FastAPI directly. Its codes and results are excluded from model prompts and speech. Public voice recognition still uses a third-party service before the kiosk sees the transcript. Pattern matching cannot identify every possible disclosure. Visitors should use the private panel for all personal information.

## Setup

1. Follow the [kiosk setup guide](raspberry_pi_kiosk/README.md) and update the kiosk virtual environment with `python -m pip install -r requirements.txt`. Use a Python 3.11 or 3.12 environment for the complete pinned stack. Check wheel availability on the target Pi.
2. Review the public files. The default `KIOSK_PUBLIC_FILES=department_faq.txt` limits retrieval to the supplied FAQ. Existing installations with extra guides must add their reviewed filenames to this comma-separated setting. Only direct UTF-8 text and Markdown files inside `knowledge_base` are considered. Keep private data out of this directory. Screening for obvious identifiers and record fields is an additional precaution.
3. Set `KIOSK_VECTOR_SEARCH=false` for keyword-only retrieval. With the default `true`, ChromaDB runs locally and may need to fetch the embedding model on first use. An unavailable index falls back to keyword search.
4. Set `GEMINI_API_KEY` to enable Gemini selection. Without it, the assistant uses the local guide. The SDK migration follows [Google’s Python migration guide](https://ai.google.dev/gemini-api/docs/migrate). The default model is `gemini-3.5-flash-lite` following [Google’s model replacement guidance](https://ai.google.dev/gemini-api/docs/deprecations). An existing `GEMINI_MODEL` setting still takes precedence. Review this setting on each installation.
5. Restart the kiosk after configuration or guide changes. The engine also exposes `refresh_knowledge_base()` for explicit refreshes. No live environment file was edited during implementation.

## How answers are selected

- The local index separates routing rules and policy passages. Matching combines normalized terms, office vocabulary and optional cosine similarity. Detail checks distinguish a published payment location from an unpublished price.
- Content hashes identify passages in the new `kiosk_public_v2` Chroma collection. Synchronization runs on demand after startup or refresh. It adds changed passages and removes obsolete entries. Returned IDs are resolved against the current public files. Old `academic_kb` data is ignored and left in place.
- When relevant candidates exist, Gemini receives the current public question, one prior public topic if needed and up to four candidate passages. It can select up to two passage IDs or decline. The kiosk renders the selected guide text. This limits open-ended paraphrasing and prevents unsupported model prose from reaching the screen or speaker. The model has no callable backend tools.
- An empty selection means that the service could not find an answer. A malformed reply, quota error, connectivity issue or timeout falls back to the local match with a short on-screen reason. The client has a 12-second timeout and one attempt. The kiosk retains its 25-second overall turn timeout.
- Session history is in memory only. `MAX_HISTORY_MESSAGES` defaults to 12 and is bounded between 2 and 40. The engine records completed turns together, avoids resending a full transcript, and discards replies for sessions cleared by Home, Back, private entry or inactivity.

## Verification

| Environment | Result |
|---|---|
| Windows, Python 3.14.2, project-pinned CustomTkinter 5.2.2 | 43 passed, 1 skipped |
| Windows, same cases with installed CustomTkinter 6.0.0 | 43 passed, 1 skipped |
| Docker, Python 3.12, network disabled, ChromaDB 0.5.20 and Google GenAI 3.12.0 | 18 passed |

These runs overlap. All 44 distinct cases passed in at least one environment. The only Windows skip was the persistent ChromaDB test, which passed in Docker. It exercised actual collection inserts, updates and removal with deterministic test embeddings. The pinned PostHog dependency resolves the incompatible telemetry call encountered during testing. ChromaDB still emits a Pydantic deprecation warning.

The tests used an in-memory HTTP transport for the real Gemini SDK, simulated SMS and voice, and hidden Tk windows at 800×480 and 1024×600. They covered source display, speech separation, silence for private records, session resets, cross-channel follow-ups, unsupported questions, invalid responses and provider failures. The Windows project virtual environment received the new Gemini SDK and passed `python -m pip check`.

To repeat, run the [kiosk tests](raspberry_pi_kiosk/README.md). In a headless environment with the pinned dependencies, run `python -B -m unittest discover -s tests -v` from `raspberry_pi_kiosk`. The display cases require a Tk display and `KIOSK_TEST_DISPLAY=1`.

Live Gemini credentials, production embedding quality, physical Pi performance, SMS delivery and real audio were not exercised. The next integration checks should include public guide questions on the target device, a network interruption and an authorized test record through the private panel.

## Changed files

Paths below are relative to `raspberry_pi_kiosk/` unless stated otherwise.

| Files | Purpose |
|---|---|
| `rag_engine.py`, `public_knowledge.py` | Gemini selection, local matching, incremental indexing and fallback |
| `assistant_policy.py`, `session_manager.py` | Private request routing, follow-ups, bounded history and session isolation |
| `office_time.py`, `ui/theme.py`, `ui/ai_screen.py` | Shared IST conversion without a Tk dependency in the engine and visible answer sources |
| `knowledge_base/department_faq.txt` | Meeting guidance and the approved Proctor follow-up criteria |
| `requirements.txt`, `.env.example` | SDK, dependency compatibility and public guide settings |
| `tests/test_kiosk_ai.py`, `tests/test_kiosk_controls.py`, `tests/test_private_flow.py`, `tests/test_display.py` | Existing assistant, privacy and touchscreen checks updated for the new interface |
| `tests/test_grounding.py`, `tests/test_vectors.py` | Retrieval, model transport and persistent vector tests |
| Kiosk and repository `README.md`, repository `PHASE_6.md` | Setup, behavior and verification |
