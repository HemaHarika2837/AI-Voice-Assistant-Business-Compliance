# Related work, the gap, and what was measured

Search done in December 2026. It was a focused web search, not a systematic review,
so say "I did not find", never "nobody has done".

## What exists

| Work | What it does | Limitation that matters here |
|---|---|---|
| GITA, the GST portal chatbot ([article](https://taxguru.in/?p=861106)) | Answers common GST portal questions; reported accuracy settled near 92% (data to Dec 2022) | FAQ and status answers; the article does not describe transaction-date rate selection |
| [TaxCalcBench](https://arxiv.org/abs/2507.16126) (2025) | Tests language models on US tax returns | Best models got under a third of returns right: they misused tax tables and made calculation errors |
| [FiscalQA Pro](https://arxiv.org/abs/2608.09393) (2026) | Versioned French tax law benchmark | Shows ordinary retrieval over current law found the date-applicable version 0% of the time. French law only |
| [German statutory QA](https://arxiv.org/abs/2605.23497) (2026) | Tests models on amended laws | Concludes date validity must be a hard constraint. German law only |
| [Vyapar AI](https://www.ijert.org/vyapar-ai-voice-first-business-assistant-for-small-enterprises-ijertv15is061078) (2026) | Voice-first Hinglish business app | Business operations, not dated GST rates |
| [ICAI GST rate calculator](https://ai.icai.org/usecases_details.php?id=135) | Form that applies Section 14 to three dates | **Closest work.** Form only: no questions in plain language or by voice, HSN lookup for services only, no published evaluation |

## The gap

On 22 Sep 2025 India changed GST rates on several hundred goods. An assistant that knows only
today's rate is wrong for a credit note, late invoice or audit query about an older
sale. When supply, invoice and payment fall on different sides of the change,
Section 14 of the CGST Act decides which rate applies. I did not find a published
question-answering system or benchmark for this in Indian GST.

## What was built

1. `reference/gst_rate_versions.csv`: 388 goods with old and new rates, extracted by
   `scripts/build_rate_table.py` from the [official release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2163555).
2. `services/rate_history.py`: finds the product and dates in the question, applies
   Section 14, and declines when a date or product is unclear.
3. A Rate-Change Checker page for the same logic as a form.

## Results (`python benchmark/evaluate.py`)

46 dated questions with one correct rate. All systems share the same table and product matcher.

| System | Correct | Wrong rate | Declined |
|---|---|---|---|
| Always today's rate | 22 | 23 | 1 |
| Invoice date only | 39 | 6 | 1 |
| **Date-aware (this project)** | **45** | **0** | **1** |

- 20 questions that should not get a rate (missing date, unclear item, not covered):
  the simple systems gave a number for 15, this one for 0.
- 40 everyday goods that are not in the list: 0 were given a rate.
- Asking for all 381 changed rows by their opening words: 347 right, 27 declined, 7 matched a row
  with a different rate. The app always shows the matched item and HSN so the user can check.

### First-run scores, before any fixes

| Set | First run | What was found |
|---|---|---|
| Held-out (40) | 40/40 | Too easy: it shares vocabulary with the alias list |
| Challenge (40) | 33/40 | 3 of my labels were wrong (goods not in the list), so 36/40 on corrected labels. One wrong rate: pan masala, a data extraction bug |
| Unlisted goods (40) | 39/40 | "Petrol" matched a petrol car. An earlier matcher was worse and was replaced before this set was frozen |

The results table above is **after** fixing these faults, so it is not a held-out score.

## Limits

- Questions were written by the project author, not by accountants or real users.
- No language model was benchmarked. The 0% and one-third figures above come from the cited papers.
- Goods only, one rate change, dates from 1 Jan 2025. The earlier rate is assumed constant from
  then until the change. Later notifications are not included.
- The release records Council recommendations. The legal text is in the CBIC notifications.
- For goods, Notification 66/2017 bases time of supply on the invoice. When the payment date
  decides the result, the app says so and asks the user to consult a CA.
- The bank-credit proviso in Section 14 (four working days) is not modelled.
- Voice: with three computer-generated clips, one was answered correctly. In the other two the
  speech service misheard or cut the sentence, and the engine gave no rate. The form is safer for three dates.
