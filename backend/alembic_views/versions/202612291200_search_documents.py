"""Keep weighted search documents in the database, for ranking search results.

``data_views.search_documents`` holds one row per searchable record: the record as ``search_all_v2`` lists it, and
its text as a weighted ``tsvector`` with names first, then jurisdictions, then summaries, then long texts. An
instrument also carries the text of its legal provisions. ``data_views.search_words`` lists the words of those
records, for correcting misspelled queries. ``app/services/search_query.py`` ranks the documents.

``refresh_all_materialized_views`` now refreshes the ``search_*`` views last, because they are built from the others.
Nothing else that exists changes, so this can be applied before the backend that uses it is deployed.
"""

from __future__ import annotations

from alembic import op

revision = "202612291200"
down_revision = "202612271626"
branch_labels = None
depends_on = None


SEARCH_NORMALIZE = r"""
CREATE OR REPLACE FUNCTION data_views.search_normalize(value TEXT)
RETURNS TEXT
LANGUAGE sql IMMUTABLE PARALLEL SAFE
AS $$
    SELECT btrim(regexp_replace(
        regexp_replace(
            lower(regexp_replace(normalize(COALESCE(value, ''), NFD), '[\u0300-\u036f]', '', 'g')),
            '(\W|_)+', ' ', 'g'
        ),
        '\m(v|vs|versus)\M', ' ', 'g'
    ))
$$
"""

SEARCH_FIELDS = """
CREATE OR REPLACE FUNCTION data_views.search_fields(record JSONB, VARIADIC fields TEXT[])
RETURNS TEXT
LANGUAGE sql IMMUTABLE PARALLEL SAFE
AS $$
    SELECT COALESCE(string_agg(data_views.search_normalize(record ->> field), ' ' ORDER BY position), '')
    FROM unnest(fields) WITH ORDINALITY AS wanted(field, position)
$$
"""

SEARCH_DOCUMENTS = """
CREATE MATERIALIZED VIEW data_views.search_documents AS
WITH provisions AS (
    SELECT
        split_part(provision.record ->> 'cold_id', ' ', 1) AS instrument,
        string_agg(data_views.search_normalize(entry.value), ' ') AS words
    FROM (
        SELECT to_jsonb(p.*) AS record FROM data_views.base_domestic_legal_provisions p
        UNION ALL
        SELECT to_jsonb(p.*) FROM data_views.base_regional_legal_provisions p
        UNION ALL
        SELECT to_jsonb(p.*) FROM data_views.base_international_legal_provisions p
    ) AS provision
    CROSS JOIN LATERAL jsonb_each_text(provision.record) AS entry (field, value)
    WHERE entry.value IS NOT NULL AND entry.field ~ '^(article|provision|title|full_text)'
    GROUP BY 1
),
records AS (
    SELECT
        s.table_name,
        s.record_id,
        s.complete_record AS record,
        s.result_date
    FROM data_views.search_all_v2(NULL, NULL, NULL, NULL, 1, 1000000, FALSE) AS s
),
texts AS (
    SELECT
        r.*,
        data_views.search_fields(
            r.record, 'cold_id', 'case_title', 'title', 'title_in_english', 'official_title',
            'abbreviation', 'name', 'set_of_rules', 'case_number', 'case_citation', 'author', 'editor',
            'publication_title', 'arbitral_institutions'
        ) AS name_text,
        data_views.search_fields(r.record, 'jurisdictions') AS jurisdiction_text,
        data_views.search_fields(
            r.record, 'question', 'adapted_question', 'themes', 'answer', 'position',
            'more_information', 'abstract', 'abstract_note', 'choice_of_law_issue', 'court_s_position',
            'relevant_facts', 'pil_provisions', 'relevant_provisions', 'award_summary', 'context', 'instance',
            'manual_tags', 'seat_town', 'nature_of_the_award'
        ) AS summary_text,
        data_views.search_fields(
            r.record, 'oup_book_quote', 'quote', 'translated_excerpt',
            'text_of_the_relevant_legal_provisions', 'english_translation', 'original_text',
            'full_text_of_the_provisions', 'publisher', 'date', 'publication_date_iso', 'publication_year', 'year',
            'in_force_from', 'doi', 'isbn'
        )
        || ' ' || COALESCE(p.words, '')
        || ' ' || CASE r.table_name
            WHEN 'Answers' THEN 'answer response'
            WHEN 'HCCH Answers' THEN 'answer hcch'
            WHEN 'Court Decisions' THEN 'court decision case law precedent judgment'
            WHEN 'Domestic Instruments' THEN 'domestic instrument legislation law statute code'
            WHEN 'Regional Instruments' THEN 'regional instrument agreement protocol'
            WHEN 'International Instruments' THEN 'international instrument treaty convention'
            WHEN 'Literature' THEN 'literature publication article book'
            WHEN 'Arbitral Awards' THEN 'arbitral award arbitration'
            WHEN 'Arbitral Rules' THEN 'arbitral rules arbitration procedure'
            ELSE ''
        END AS body_text
    FROM records r
    LEFT JOIN provisions p ON p.instrument = r.record ->> 'cold_id'
)
SELECT
    t.table_name,
    t.record_id,
    t.record AS complete_record,
    t.result_date,
    t.record ->> 'jurisdictions' AS jurisdictions,
    t.record ->> 'themes' AS themes,
    t.record ->> 'question' AS question,
    t.table_name = 'Answers' AND COALESCE(t.record ->> 'answer', '') ILIKE '%no data%' AS unanswered,
    CASE
        WHEN t.table_name = 'Court Decisions' AND (t.record ->> 'case_rank')::NUMERIC <= 5 THEN 0.6
        WHEN t.table_name = 'Answers' AND lower(btrim(t.record ->> 'answer')) IN (
            'not applicable', 'jurisdiction does not cover this question', 'no information', 'nothing found'
        ) THEN 0.6
        ELSE 1.0
    END::REAL AS usefulness,
    ARRAY(
        SELECT DISTINCT strip(to_tsvector('english', data_views.search_normalize(t.record ->> field)))::TEXT
        FROM
            unnest(ARRAY[
                'cold_id', 'case_title', 'case_citation', 'title', 'title_in_english', 'official_title',
                'abbreviation', 'name', 'set_of_rules'
            ]) AS field
        WHERE data_views.search_normalize(t.record ->> field) <> ''
    ) AS names,
    concat_ws(' ', t.name_text, t.jurisdiction_text, t.summary_text) AS vocabulary,
    to_tsvector('english', data_views.search_fields(t.record, 'question', 'adapted_question', 'themes')) AS topics,
    setweight(to_tsvector('english', t.name_text), 'A')
    || setweight(to_tsvector('english', t.jurisdiction_text), 'B')
    || setweight(to_tsvector('english', t.summary_text), 'C')
    || setweight(to_tsvector('english', left(t.body_text, 500000)), 'D') AS document
FROM texts t;

CREATE UNIQUE INDEX idx_search_documents_record ON data_views.search_documents (table_name, record_id);
CREATE INDEX idx_search_documents_document ON data_views.search_documents USING gin (document);
"""

SEARCH_WORDS = """
CREATE MATERIALIZED VIEW data_views.search_words AS
SELECT
    word,
    ndoc AS records
FROM ts_stat('SELECT to_tsvector(''simple'', vocabulary) FROM data_views.search_documents')
WHERE word !~ '[0-9]' AND length(word) >= 4;

CREATE UNIQUE INDEX idx_search_words_word ON data_views.search_words (word);
"""

REFRESH_SEARCH_VIEWS_LAST = r"""
CREATE OR REPLACE FUNCTION data_views.refresh_all_materialized_views()
RETURNS VOID AS $$
DECLARE
    view_name TEXT;
    has_unique_index BOOLEAN;
BEGIN
    FOR view_name IN
        SELECT matviewname FROM pg_matviews WHERE schemaname = 'data_views'
        ORDER BY matviewname LIKE 'search\_%', matviewname
    LOOP
        SELECT EXISTS (
            SELECT 1 FROM pg_index i
            JOIN pg_class c ON c.oid = i.indexrelid
            JOIN pg_class t ON t.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = 'data_views'
            AND t.relname = view_name
            AND i.indisunique
        ) INTO has_unique_index;

        IF has_unique_index THEN
            EXECUTE format('REFRESH MATERIALIZED VIEW CONCURRENTLY data_views.%I', view_name);
        ELSE
            EXECUTE format('REFRESH MATERIALIZED VIEW data_views.%I', view_name);
            RAISE NOTICE 'Materialized view data_views.% refreshed non-concurrently (no unique index)', view_name;
        END IF;
    END LOOP;
END;
$$ LANGUAGE plpgsql
"""

REFRESH_IN_ANY_ORDER = """
CREATE OR REPLACE FUNCTION data_views.refresh_all_materialized_views()
RETURNS VOID AS $$
DECLARE
    view_name TEXT;
    has_unique_index BOOLEAN;
BEGIN
    FOR view_name IN
        SELECT matviewname FROM pg_matviews WHERE schemaname = 'data_views'
    LOOP
        SELECT EXISTS (
            SELECT 1 FROM pg_index i
            JOIN pg_class c ON c.oid = i.indexrelid
            JOIN pg_class t ON t.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = 'data_views'
            AND t.relname = view_name
            AND i.indisunique
        ) INTO has_unique_index;

        IF has_unique_index THEN
            EXECUTE format('REFRESH MATERIALIZED VIEW CONCURRENTLY data_views.%I', view_name);
        ELSE
            EXECUTE format('REFRESH MATERIALIZED VIEW data_views.%I', view_name);
            RAISE NOTICE 'Materialized view data_views.% refreshed non-concurrently (no unique index)', view_name;
        END IF;
    END LOOP;
END;
$$ LANGUAGE plpgsql
"""


def upgrade() -> None:
    op.execute(SEARCH_NORMALIZE)
    op.execute(SEARCH_FIELDS)
    op.execute(SEARCH_DOCUMENTS)
    op.execute(SEARCH_WORDS)
    op.execute("ANALYZE data_views.search_documents")
    op.execute("ANALYZE data_views.search_words")
    op.execute(REFRESH_SEARCH_VIEWS_LAST)


def downgrade() -> None:
    op.execute(REFRESH_IN_ANY_ORDER)
    op.execute("DROP MATERIALIZED VIEW data_views.search_words")
    op.execute("DROP MATERIALIZED VIEW data_views.search_documents")
    op.execute("DROP FUNCTION data_views.search_fields(JSONB, TEXT[])")
    op.execute("DROP FUNCTION data_views.search_normalize(TEXT)")
