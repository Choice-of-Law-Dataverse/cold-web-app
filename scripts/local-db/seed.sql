BEGIN;

DO $$
BEGIN
    IF current_database() <> 'cold_local' THEN
        RAISE EXCEPTION 'This fixture requires an empty cold_local database';
    END IF;
END
$$;

CREATE SCHEMA data_views;

CREATE TABLE public."Jurisdictions" (
    id integer PRIMARY KEY,
    "Alpha_3_Code" text UNIQUE NOT NULL,
    "Name" text NOT NULL,
    "Region" text NOT NULL,
    "Legal_Family" text NOT NULL,
    "Irrelevant_" boolean NOT NULL DEFAULT false
);

INSERT INTO public."Jurisdictions" (id, "Alpha_3_Code", "Name", "Region", "Legal_Family") VALUES
    (1, 'CHE', 'Switzerland', 'Europe', 'Civil Law'),
    (2, 'CAN', 'Canada', 'North America', 'Mixed'),
    (3, 'BRA', 'Brazil', 'South America', 'Civil Law'),
    (4, 'MOZ', 'Mozambique', 'Africa', 'Civil Law'),
    (5, 'EUR', 'European Union', 'Europe', 'Mixed'),
    (6, 'GBR', 'United Kingdom', 'Europe', 'Common Law'),
    (7, 'USA', 'United States of America', 'North America', 'Common Law'),
    (8, 'CHN', 'China (Mainland)', 'Asia', 'Civil Law');

CREATE VIEW data_views.base_jurisdictions AS
SELECT id, "Alpha_3_Code" AS cold_id, "Alpha_3_Code" AS alpha_3_code,
       "Name" AS name, "Region" AS region, "Legal_Family" AS legal_family,
       "Irrelevant_" AS irrelevant, 'Local sample data for testing.'::text AS jurisdiction_summary
FROM public."Jurisdictions";

CREATE TABLE data_views.base_questions (
    id integer PRIMARY KEY,
    cold_id text UNIQUE NOT NULL,
    question_number text NOT NULL,
    question text NOT NULL,
    primary_theme text NOT NULL
);

INSERT INTO data_views.base_questions VALUES
    (1, '03-PA', '03', 'Does the sample contract include a choice-of-law clause?', 'Party Autonomy'),
    (2, '09-FoC', '09', 'Does the sample clause name a national law?', 'Freedom of Choice');

CREATE TABLE public."Answers" (
    id integer PRIMARY KEY,
    jurisdiction_id integer NOT NULL REFERENCES public."Jurisdictions",
    question_id integer NOT NULL REFERENCES data_views.base_questions,
    "Answer" text NOT NULL,
    UNIQUE (jurisdiction_id, question_id)
);

INSERT INTO public."Answers" VALUES
    (1, 1, 1, 'Yes'), (2, 1, 2, 'Yes'),
    (3, 2, 1, 'Yes'), (4, 2, 2, 'No'),
    (5, 3, 1, 'Yes'), (6, 3, 2, 'No data'),
    (7, 4, 1, 'No data'), (8, 4, 2, 'No data'),
    (9, 5, 1, 'Yes'), (10, 5, 2, 'Yes'),
    (11, 6, 1, 'Yes'), (12, 6, 2, 'Yes'),
    (13, 7, 1, 'No'), (14, 7, 2, 'Not applicable'),
    (15, 8, 1, 'Yes'), (16, 8, 2, 'No');

CREATE VIEW public."_nc_m2m_Jurisdictions_Answers" AS
SELECT jurisdiction_id AS "Jurisdictions_id", id AS "Answers_id" FROM public."Answers";

CREATE VIEW data_views.base_answers AS
SELECT a.id, j.cold_id || '_' || q.cold_id AS cold_id, a."Answer" AS answer,
       j.cold_id AS jurisdictions_alpha_3_code, j.region AS jurisdictions_region,
       j.irrelevant AS jurisdictions_irrelevant, j.name AS jurisdictions,
       q.cold_id AS question_cold_id, q.question, q.primary_theme AS themes
FROM public."Answers" a
JOIN data_views.base_jurisdictions j ON j.id = a.jurisdiction_id
JOIN data_views.base_questions q ON q.id = a.question_id;

CREATE VIEW data_views.answers AS
SELECT id, question AS "Questions", jurisdictions AS "Jurisdictions", themes AS "Themes"
FROM data_views.base_answers;

CREATE FUNCTION data_views.get_entity_detail(requested_table text, requested_id text)
RETURNS TABLE (source_table text, record_id integer, cold_id text, base_record jsonb, relations jsonb)
LANGUAGE sql STABLE AS $$
    SELECT 'Jurisdictions', j.id, j.cold_id, to_jsonb(j), '{}'::jsonb
    FROM data_views.base_jurisdictions j
    WHERE requested_table = 'Jurisdictions' AND j.cold_id = requested_id
    UNION ALL
    SELECT 'Questions', q.id, q.cold_id, to_jsonb(q), '{}'::jsonb
    FROM data_views.base_questions q
    WHERE requested_table = 'Questions' AND q.cold_id = requested_id
    UNION ALL
    SELECT 'Answers', a.id, a.cold_id, to_jsonb(a),
           jsonb_build_object('jurisdictions', jsonb_build_array(j), 'questions', jsonb_build_array(q))
    FROM data_views.base_answers a
    JOIN data_views.base_jurisdictions j ON j.cold_id = a.jurisdictions_alpha_3_code
    JOIN data_views.base_questions q ON q.cold_id = a.question_cold_id
    WHERE requested_table = 'Answers' AND a.cold_id = requested_id
$$;

CREATE TABLE data_views.base_court_decisions (
    id integer, cold_id text, jurisdictions_alpha_3_code text, case_rank integer,
    case_citation text, case_title text, date text, publication_date_iso text
);
CREATE TABLE public."_nc_m2m_Jurisdictions_Court_Decisions" ("Jurisdictions_id" integer, "Court_Decisions_id" integer);
CREATE TABLE data_views.base_domestic_instruments (
    id integer, cold_id text, jurisdictions_alpha_3_code text, date text,
    title_in_english text, official_title text, abbreviation text, compatible_with_the_hcch_principles boolean
);
CREATE TABLE data_views.domestic_instruments (id integer, "Jurisdictions" text);

CREATE TABLE data_views.base_literature (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_regional_instruments (id integer);
CREATE TABLE data_views.base_international_instruments (id integer);
CREATE TABLE data_views.base_arbitral_awards (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_arbitral_institutions (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_arbitral_rules (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_arbitral_provisions (id integer);
CREATE TABLE data_views.base_specialists (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_hcch_answers (id integer);
CREATE TABLE data_views.base_domestic_legal_provisions (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_regional_legal_provisions (id integer);
CREATE TABLE data_views.base_international_legal_provisions (id integer);

COMMIT;
