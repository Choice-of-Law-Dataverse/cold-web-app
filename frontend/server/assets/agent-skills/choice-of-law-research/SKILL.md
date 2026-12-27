---
name: choice-of-law-research
description: Research how jurisdictions treat choice of law and party autonomy in international commercial contracts, using the Choice of Law Dataverse (CoLD). Use when a question concerns the law governing a cross-border contract, court decisions on choice of law, or national, regional, and international choice of law rules.
---

# Choice of Law Research with CoLD

CoLD is an open database of court decisions, legislation, conventions, arbitral
materials, literature, and jurisdiction reports on choice of law in international
commercial contracts. Reading it needs no account or API key.

## Choose How to Connect

- **MCP**: connect to `https://cold.global/mcp` (Streamable HTTP) and use
  `search_cold`, `get_cold_record`, and `read_cold_guide`.
- **HTTP**: call the JSON API at `https://api.cold.global/api/v1`. Its OpenAPI
  description is at `https://api.cold.global/api/v1/openapi.json`.
- **Pages**: append `.md` to the path of a `https://cold.global` page to read it
  as Markdown, for example `https://cold.global/jurisdiction/CHE.md`.

## Find Records

Search with the legal concept, and pass the jurisdiction as a filter instead of
adding it to the search words:

```
GET https://api.cold.global/api/v1/search/?search_string=party%20autonomy&jurisdictions=Switzerland&page=1&page_size=10
```

`totalMatches` is the size of the whole result set. Request further pages before
concluding that something is not covered. If a search returns nothing, try a
broader or synonymous term, such as "freedom of choice" for "party autonomy".

Add `tables`, such as `tables=Court%20Decisions`, to search one kind of record;
in `search_cold` the filter is `entryType`. Search never returns jurisdictions,
legal provisions, arbitral institutions, or specialists. Open a jurisdiction by
its three-letter code, such as `table=Jurisdictions&id=CHE`, and find the IDs of
the others in the `relations` of the records they belong to.

## Read a Record in Full

Search results are summaries. Before relying on one, fetch the record using the
`sourceTable` and `coldId` of the result:

```
GET https://api.cold.global/api/v1/search/details?table=Court%20Decisions&id=CD-CHE-1030
```

The response includes related records, such as the provisions a decision applies.

## Check Terms and Methodology

The glossary defines the private international law terms CoLD uses, such as
"dépeçage" and "tacit choice". The methodology explains how the data is produced
and lists the questionnaire behind the jurisdiction answers. Read them with
`read_cold_guide`, or at `https://cold.global/learn/glossary.md` and
`https://cold.global/learn/methodology.md`, before defining a term or explaining
where an answer comes from.

## Answer and Cite

- Separate what the primary source says from CoLD's summary or analysis of it.
- Name the jurisdiction and the date of each source. Law changes, and a record
  may predate a reform.
- Say when CoLD has no record on a point. Missing data does not show that a
  jurisdiction has no rule.
- Link each record you rely on, for example
  `https://cold.global/court-decision/CD-CHE-1030`, and credit the Choice of Law
  Dataverse. Content is licensed CC BY 4.0.
- CoLD is a research resource. Do not present its content as legal advice.
