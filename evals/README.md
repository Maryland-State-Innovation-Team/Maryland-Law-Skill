# Evaluation

Two kinds of evaluation were used to develop and tune the skill's guidance and `scripts/mdlaw.py`.

## Files

| File | Purpose |
|---|---|
| `questions.json` | 40 development questions (24 from residents, 16 from agency staff), each with gold citations (`gold`, any of which counts), key facts, and a keyword `query` written the way the search guide recommends |
| `heldout.json` | 18 held-out questions on topics that are **not** mentioned in the skill's guidance, used only to check the final guidance |
| `agent_prompt.md` | Prompt template given to agent evaluators (read SKILL.md, answer from the files only, log every command, give feedback) |
| `run_search_eval.py` | Retrieval benchmark: does `mdlaw.py search` rank a gold provision in the top k for the raw question and for the reformulated `query`? |

```bash
python evals/run_search_eval.py -k 10                       # dev set
python evals/run_search_eval.py --data /fast/disk/maryland-law  # same, against a copy on a faster disk
```

## Results (data version 2026.12.08)

### Retrieval benchmark (dev set, `mdlaw.py search`, hit@10)

| Query form | Hit@10 | Correct section ranked #1 | MRR |
|---|---|---|---|
| Raw natural-language question | 22/40 | - | - |
| Keyword reformulation (as the guide teaches), original length normalization | 40/40 | 30/40 | 0.840 |
| Keyword reformulation, tuned length normalization (`LEN_B0=0.5, LEN_B=0.5, LEN_AVG=6000`) | 40/40 | 34/40 | 0.897 |

Takeaway: the single biggest factor is **translating the question into statutory vocabulary**
(e.g. "sick leave" -> `earned sick and safe leave`). That instruction is step 2 of SKILL.md.

### Agent evaluation, round 1 (dev set, 4 agents x 10 questions)

Agents followed only SKILL.md (plus whatever it pointed to) against a copy of the skill.

- **40/40** answers cited the controlling provision and stated the key fact correctly; one gold "fact"
  (a weekly job-contact count for unemployment) turned out not to be in the law text, and the agent
  correctly said so.
- ~3 tool calls per question on average (range 1-6).
- One substantive catch: COMAR 29.03.02.03 still lists a "good and substantial reason" requirement
  for handgun carry permits that PS § 5-306 no longer contains - now a documented pitfall ("COMAR can lag").

Friction reported, and what changed:

| Feedback | Change |
|---|---|
| Mapping a grep hit to a pinpoint citation took manual awk | `mdlaw.py where FILE:LINE` -> `Md. Code, Real Property § 8-203(e)(4)` + Source URL |
| `get` truncated long sections; notice easy to miss | single sections never truncated; pinpoint `get "RP 8-203(e)"`; line spans `file:441-659` |
| Operative numbers live in definitions | `mdlaw.py defs "personal use amount"` |
| `Env`, `Envir.` not accepted | more abbreviations + "did you mean" suggestions |
| `python` not installed, only `python3` | docs use `python3` |
| Degree sign (`135°F`), rates in cents, numbers spelled out | added to search guide |
| Penalties in other articles; special-case vs general sections; stale COMAR; when to stop | added to pitfalls |
| Read the topic map up front | SKILL.md step 1 now says so |
| Data version for the disclaimer | printed in every `mdlaw.py` footer |

### Agent evaluation, round 2 (held-out set, 3 agents x 6 questions, after the round-1 changes)

- **18/18** answers cited the controlling provision and stated the gold fact (e.g. 70 mph interstate
  cap, 5% late-fee cap, 180-day emergency regulation limit, three-fifths veto override, 1:3 infant ratio).
- ~3.7 tool calls per question (range 2-6), plus 2 for reading SKILL.md and the search guide.
- Agents also flagged apparent drafting inconsistencies in the source text (e.g. HG § 24-305(b)(3)(ii)
  "including the assistance" vs. BR § 16.7-204.1(b)(2)(ii) "without the assistance" of a device;
  COMAR 10.17.01.02B(25)(f)(v) cross-reference). These are reproduced as published, not corrected.

Friction reported, and what changed:

| Feedback | Change |
|---|---|
| Sections with a future version (e.g. CR § 10-110 effective 2030) - pinpoint `get` ran into it; guide wrongly said only the current version is included | builder now marks `### Version: § 10-110 // EFFECTIVE ... //`; pinpoints stay in the current version; `get` notes other versions; guide corrected |
| Malformed pinpoints `§ 8A-404(1)(2)`, `(g)(1)(iv)(5)` | nesting fixed for unlettered lead-ins; `1.`/`A.` levels print without parentheses (`(g)(1)(iv)5`, `B(7)`) |
| `defs` missed `"X" and "Y" mean`; printed only the first line of list definitions | both fixed |
| Long sections (TP § 14-833, FL § 12-204 schedule) needed sed/grep outlines | `toc "TP 14-833" [--depth 2]` outlines a section |
| "late fee" vs. `penalty for the late payment`; vape, septic, dog bite vocabulary | synonyms added |
| COMAR index grep crowded by other titles; COMAR cites statutes without a space | tips added |

### Agent evaluation, AG opinions (`oag_questions.json`, 1 agent x 6 questions)

- **6/6** answers found the controlling opinion (first try in every case, by grepping
  `oag_opinions/INDEX.md`), quoted its conclusion, and checked current law. In two cases that check changed
  the practical answer: a 2014 statute (GP § 4-341) now protects e-mail addresses on government
  distribution lists, narrowing 97 Op. Att'y Gen. 95 (2012); and dual agency, approved with disclosure in
  78 Op. Att'y Gen. 20 (1993), is now governed by BOP § 17-530.1.
- ~4 tool calls per question.

Changes from feedback: `get --conclusion`; full (untruncated) summaries and `[Editor's Note]` flags in
`oag_opinions/INDEX.md`; SKILL.md guidance to check current law beyond the cited sections, on inconsistent
`§` spacing in opinions, and on common recodifications (PIA: SG §§ 10-611 to 10-630 -> GP Title 4).
