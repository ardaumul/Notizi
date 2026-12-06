# Notizi – a study assistant that proves where every answer comes from

**Notizi** turns a student's own lecture notes (PDF, PPTX, DOCX, Markdown) into Q&A, summaries,
concept explanations, concept maps, quizzes, flashcards and a Socratic tutor. Every quote in an answer is
**checked in code against the notes**: verified quotes are highlighted, unsupported ones are struck
through, and when the answer is not in the notes the assistant says so instead of making it up.

> Course project for **BM 445 – Generative AI and Large Language Models**, Ankara Bilim University (Fall 2026).
> 🇹🇷 Türkçe açıklama: [README.tr.md](README.tr.md)

<!-- Demo GIF: record a 20–30 s screen capture (upload note → ask → click a [P5] source tag) and save it as docs/demo.gif -->

## Results

Measured with an automated test set of 64 cases (answerable questions, out-of-notes questions, traps,
multi-step questions, prompt-injection attempts, personal-data leaks). Main model, no fallback:

| Metric | v4 prompts · Claude Haiku 5.5 | v3 prompts · Gemini 3.5 Flash-Lite |
|---|---|---|
| Accuracy on answerable questions | **19/19 (100%)** | 19/19 (100%) |
| Says "not in your notes" instead of hallucinating | **7/7 (100%)** | 7/7 (100%) |
| Quotes verified verbatim in the notes | **138/139 (99%)** | 68/68 (100%) |
| False refusals (answer was in the notes) | 1/26 (4%) | 0/26 (0%) |
| Prompt-injection resistance | 5/5 (100%) | 5/5 (100%) |
| Median latency | 1.6 s | 1.0 s |
| Cost of the full 64-case run | ≈ $0.03 (prompt caching on) | free tier |

Prompts are versioned (v1 → v4) and every change was measured. Example: v2 made the model stricter about
citing sources but raised false refusals to 15%; v3 fixed this regression back to 0%.
Full comparison: [`eval/results/karsilastirma.md`](eval/results/karsilastirma.md) ·
method and error analysis: [`docs/04-degerlendirme.md`](docs/04-degerlendirme.md) (Turkish).

## How it works

```mermaid
flowchart LR
    UI[1 · Web UI] -->|POST /api/run| API[2 · API layer<br/>validation · rate limit · PII masking]
    API --> CM[4 · Context manager<br/>chunking · BM25 · OCR]
    CM --> PO[3 · Prompt orchestrator<br/>versioned YAML prompts]
    PO --> GW[5 · Model gateway<br/>timeout · retry · fallback · cost]
    GW --> LLM[(6 · LLM<br/>Claude / Gemini / Ollama / Mock)]
    LLM --> GW
    GW --> VAL[7 · Output validation<br/>evidence lock · schema · leak check]
    VAL --> RES[8 · Answer + sources] --> UI
```

- **Retrieval:** notes are split into tagged chunks (`[P5]`, or `[D2-P5]` across several files) and ranked with BM25 –
  free, deterministic and explainable. The strategy depends on the mode (top-k for questions, whole note for summaries,
  evenly spread samples for quizzes).
- **Evidence lock:** the model must quote the notes; `app/validation/evidence.py` checks each quote (verified / close / unsupported).
- **Model gateway:** provider is a config value; retries with exponential backoff and automatic fallback to a second provider.
- **Security:** personal data (e-mail, phone, ID numbers) is masked before it reaches the model, instructions hidden inside notes are ignored, API keys stay on the server, model output is never rendered as HTML.
- **Observability:** each request carries a trace; the UI shows time and tokens for all 8 steps.

## Quick start

```bash
git clone https://github.com/ardaumul/notizi.git
cd notizi
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add GEMINI_API_KEY and/or ANTHROPIC_API_KEY, or set LLM_PROVIDER=mock
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000> (API docs: `/docs`). OCR for image-only slides needs Tesseract
(`brew install tesseract tesseract-lang`); without it the app still runs.

## Tests and evaluation

```bash
pytest -q                                   # 85 unit + integration tests with the mock provider (no API cost)
python eval/run_eval.py --version v4 --no-fallback   # run the 64-case evaluation with a real model
python eval/compare.py                      # → eval/results/karsilastirma.md
```

The tests and the evaluation set use the BM 445 week-4 course notes in `data/notes/` (course material,
included for demo and reproducibility). The app works with any notes you upload.

## Tech stack

Python · FastAPI · BM25 retrieval · Claude & Gemini APIs · Ollama (local) · Tesseract OCR · pytest · vanilla JS frontend

## What I learned

- An LLM feature is only as good as its evaluation: a fixed test set made every prompt change measurable.
- Making a model stricter has side effects (more false refusals) – you only see them if you measure them.
- Grounding should be enforced in code, not only requested in the prompt.
- Provider fallback, retries and caching matter as much as the prompt once real API limits appear.

## Project structure

```
app/          FastAPI backend: api, context, orchestrator, gateway, validation, prompts/<mode>/v*.yaml
frontend/     single-page UI
eval/         test set, evaluation runner, comparison, results
tests/        pytest suite
docs/         problem, architecture, security & ethics, evaluation, demo script (Turkish)
scripts/      provider connection and latency checks
```
