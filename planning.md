# Provenance Guard Specification

## 1. Detection Signals

We use two distinct signals to evaluate text:

- **Signal 1: LLM-based classification (Groq llama-3.3-70b-versatile)**
  - **Measures:** Semantic coherence, narrative flow, and common AI tropes (e.g., "In conclusion", "It is important to note").
  - **Why:** AI writing often has a distinct structural signature and uses overly balanced, non-committal phrasing.
  - **Misses:** Can misclassify highly formal, academic, or corporate human writing as AI because of similar structural patterns.
  - **Output:** A float `[0.0, 1.0]` representing the probability of AI generation.

- **Signal 2: Stylometric heuristics**
  - **Measures:** Sentence length variance and Type-Token Ratio (vocabulary diversity).
  - **Why:** AI models optimize for average likelihood, leading to predictable sentence lengths and less varied vocabulary. Humans tend to write "bursty" text with varied sentence structures.
  - **Misses:** Fails on short texts (not enough data for variance) or highly structured human text (like a patterned poem).
  - **Output:** A float `[0.0, 1.0]` representing stylistic uniformity (higher = more AI-like).

## 2. Uncertainty Representation

- **Confidence Score Meaning:** A score of 0.60 means the system detects some AI-like patterns, but there is a significant chance it is formal human writing or lightly edited human text. The system acknowledges this uncertainty rather than forcing a binary classification.
- **Combining Signals:** The combined confidence score is a weighted average: `(0.6 * LLM_Score) + (0.4 * Stylometric_Score)`.
- **Thresholds:**
  - `[0.0, 0.40]`: Likely Human
  - `(0.40, 0.75)`: Uncertain
  - `[0.75, 1.0]`: Likely AI

## 3. Transparency Label Design

Based on the confidence score thresholds, the system will output the following exact text for the transparency label:

- **High-confidence AI (`>= 0.75`):** "This content exhibits strong patterns typical of AI generation. Attribution: Likely AI."
- **Uncertain (`> 0.40` and `< 0.75`):** "This content has mixed signals. It may be heavily edited human work or a mix of human and AI. Attribution: Uncertain."
- **High-confidence Human (`<= 0.40`):** "This content exhibits natural variability and reads like human work. Attribution: Likely Human."

## 4. Appeals Workflow

- **Who:** The creator of the content.
- **Information provided:** The `content_id` and their `creator_reasoning` (why they believe the classification is incorrect).
- **System Action:** The `/appeal` endpoint updates the `status` column in the SQLite `submissions` table to `under_review` and saves the `appeal_reasoning`.
- **Reviewer View:** A human reviewer querying the database sees the original text, both signal scores, the combined confidence score, the original label, and the creator's written reasoning.

## 5. Anticipated Edge Cases

1. **Highly patterned poetry:** A poem with deliberate repetition and simple vocabulary might score low on variance and vocabulary diversity, causing the stylometric signal to falsely flag it as AI.
2. **Extremely short text:** A two-sentence submission lacks enough data for reliable stylometric variance and LLM context, likely resulting in a noisy "Uncertain" score or a false positive/negative.

## Architecture

**Narrative:**
When a text is submitted via `POST /submit`, it is logged in the SQLite audit log. It is then evaluated by Signal 1 (Groq LLM) and Signal 2 (Stylometric Heuristics). Both signals output a score from 0.0 to 1.0. A scoring engine calculates a weighted confidence score (60% LLM, 40% Stylometric). The label generator assigns a transparency label based on this confidence score. The final decision is updated in the audit log, and the API returns the result with a `content_id`. If a creator contests the decision, they call `POST /appeal` with the `content_id` and reasoning, which updates the audit log's status to "under review".

**Diagram:**
```
+---------------+         +---------------------+
| User/Creator  |  POST   |   Flask API        |
|               |-------->|   /submit          |
+---------------+         +---------------------+
       |                            |
       |                            v
       |               +----------------------------+
       |               | Log Submission (SQLite)    |
       |               +----------------------------+
       |                            |
       |             +--------------+--------------+
       |             |                             |
       |             v                             v
       |   +-------------------+         +-----------------------+
       |   | Signal 1: Groq    |         | Signal 2: Stylometric |
       |   | LLM Evaluation    |         | Heuristics            |
       |   +-------------------+         +-----------------------+
       |             |                             |
       |             +--------------+--------------+
       |                            v
       |                 +----------------------+
       |                 | Scoring Engine       |
       |                 | (60% S1 + 40% S2)    |
       |                 +----------------------+
       |                            |
       |                            v
       |                 +----------------------+
       |                 | Label Generator      |
       |                 +----------------------+
       |                            |
       |                            v
       |               +----------------------------+
       |               | Update Audit Log (SQLite)  |
       |               +----------------------------+
       |                            |
       |  Response: Attribution, Confidence, Label  |
       |<-------------------------------------------+
       |
       |
       |  POST /appeal
       |---------------------------------> +---------------------+
                                           | Flask API: /appeal  |
                                           +---------------------+
                                                      |
                                                      v
                                           +----------------------------+
                                           | Update Status & Reason     |
                                           | in Audit Log (SQLite)      |
                                           +----------------------------+
```

## AI Tool Plan

- **M3 (Submission endpoint + first signal):** Provided the "Detection signals" section and the architecture diagram. Requested a Flask app skeleton with a POST `/submit` route, SQLite setup for the audit log, and the Groq LLM signal function returning a float score. Verification involves hitting `/submit` with curl to ensure the API and DB work.
- **M4 (Second signal + confidence scoring):** Provided the "Detection signals", "Uncertainty representation", and architecture diagram. Requested the stylometric function (calculating variance and TTR) and the scoring logic that weights them 60/40. Verification involves testing the 4 inputs provided in the spec and observing if scores vary meaningfully.
- **M5 (Production layer):** Provided the "Transparency label design", "Appeals workflow", and architecture diagram. Requested the label generation function, the POST `/appeal` endpoint, and Flask-Limiter integration. Verification involves testing rate limits, appealing a past submission and checking the database status change, and triggering all 3 labels.
