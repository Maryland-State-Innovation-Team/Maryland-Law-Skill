# Case law with the CourtListener MCP (optional)

This skill contains the **text** of Maryland law and Attorney General opinions, but **no case law**.
Courts decide what statutes and regulations mean, so for questions about how a provision has been
interpreted or applied, supplement the skill with court decisions from
[CourtListener](https://www.courtlistener.com/), a free, non-profit legal research service run by
[Free Law Project](https://free.law/). Use this file only if a CourtListener MCP server is connected
(tools named like `courtlistener` `search`, `search_document`, `read_document`, `analyze_citations`).
If it is not connected, tell the user the answer does not account for case law.

**Configured but not working? Ask the user to re-authenticate - don't silently skip case law.** The OAuth
session expires. When that happens the server can still show as *connected* while its tools fail to load
(no `courtlistener` tools are available, or a system note says listing its tools failed), or calls return
authentication errors. Stop and tell the user something like: "CourtListener is configured but needs
re-authentication. In Claude Code, run `/mcp`, select **courtlistener**, and re-authenticate (a browser
sign-in opens); then tell me to continue." Wait for the reply, then retry. Answer without case law only if
the user declines, or if re-authentication fails, and say so in the answer.

## Setup (for the user)

- Create a free account at <https://www.courtlistener.com/>.
- Claude Code: `claude mcp add --transport http courtlistener https://mcp.courtlistener.com/`, then the first
  tool call opens a browser to sign in (OAuth); `/mcp` shows status and is also where you re-authenticate
  when the sign-in expires. Claude/ChatGPT apps: add CourtListener
  from the connector directory. Instructions:
  <https://wiki.free.law/c/courtlistener/help/api/mcp/using-the-courtlistener-mcp-in-claude-chatgpt-and-other-ai-assistants>

## Rate limits - budget every call

Free accounts are limited to **5 requests per minute, 50 per hour, and 125 per day** (rolling windows; the
strictest applies). See CourtListener's [API documentation](https://wiki.free.law/c/courtlistener/help/api/rest/v4/overview)
for current limits, and Free Law Project's [membership page](https://free.law/membership/) for higher limits,
which also support the non-profit.

Observed costs (free account):

| Tool | Cost |
|---|---|
| `get_api_usage` | free (own limit) - check it before and during research |
| `extract_citations` | free (runs locally) |
| `search` | ~2 requests |
| `search_document` (up to 10 opinions per call) | about 1 request - batch opinion IDs (large batches were sometimes throttled when the usage check showed 1-2 requests left, so keep a margin) |
| `read_document` | 1 request per call - prefer `search_document` snippets |
| `analyze_citations` | counted in citations (60/min), not requests |

So a typical question should use **3-8 requests**: one or two targeted searches, one batched
`search_document`, optionally one `read_document`. Stop and tell the user if you hit a 429, rather than
retrying in a loop. Two searches plus one batched lookup already reach the per-minute cap: space calls at
least ~15 seconds apart, or check `get_api_usage` and wait for `reset_at`.

## Maryland court IDs

| CourtListener `court` | Court |
|---|---|
| `md` | Supreme Court of Maryland (named "Court of Appeals of Maryland" before Dec. 14, 2022; CourtListener still uses the old name) |
| `mdctspecapp` | Appellate Court of Maryland (formerly Court of Special Appeals) |
| `mdd`, `ca4`, `mdb` | U.S. District Court for Maryland, Fourth Circuit, U.S. Bankruptcy Court for Maryland |
| `mdag` | Maryland AG opinions (~490; this skill's `oag_opinions/` is more complete - use it instead) |

Coverage of Maryland appellate opinions is current to within weeks (52,000+ opinions as of Dec. 2026).

## Research pattern

1. **Find the provision in this skill first** (`mdlaw.py get "RP 8-203"`), and note its current text.
2. **Search for decisions citing it**, restricted to Maryland courts, by relevance. Opinions cite the
   Code many ways ("Real Prop. § 8-203", "§ 8-203 of the Real Property Article", "RP § 8-203"), and a bare
   section number matches other articles, so pair it with the article name and a subject term:
   - `search(q='"Real Property" AND ("§ 8-203" OR "section 8-203") AND "security deposit"',
      court="md mdctspecapp", num_results=8, fields=["caseName","dateFiled","citation","court_id","cluster_id","status"])`
   - For conceptual questions without a known section, use `semantic=true` with a plain-language question.
   - Use `order_by="citeCount desc"` only to find leading cases; it favors well-cited cases that merely
     mention the term.
3. **Check what each case holds**, cheaply: `search_document(opinion_id=[id1, id2, id3], query="8-203")`
   returns the passages that discuss the section. Read more with `read_document` only when needed, and
   check `cluster_opinions` for concurrences/dissents.
4. **Compare with the current statute.** Decisions interpret the version in force at the time. Example:
   *Cerrato v. Garner*, 290 A.3d 1082 (Md. App. 2023), describes RP § 8-203(b)'s cap as two months' rent;
   the current text in `statute/` is one month's rent. Say when a case predates an amendment.
5. **Verify citations** before giving them - including those quoted in AG opinions or written by you:
   `analyze_citations(text=...)` marks each citation `found`, `ambiguous`, or `not_found`.
6. **Cite and link**: `Pak v. Hoang, 378 Md. 315, 835 A.2d 1185 (2003)` -
   `https://www.courtlistener.com/opinion/<cluster_id>/x/`. Prefer the official reporter (Md., Md. App.) and
   note unreported Appellate Court opinions as such (they are not precedent; see Md. Rule 1-104).

## Caveats to pass on

- Search finds decisions; it does not tell you whether a holding is still good law. Look for later cases
  citing it (search its citation, e.g. `q='"378 Md. 315"'`) and say this is not a citator.
- CourtListener is an unofficial, free source; text may contain OCR or conversion errors. Verify important
  quotations against the official opinion from the Maryland Judiciary.
- This remains research, not legal advice.
