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
    (8, 'CHN', 'China (Mainland)', 'Asia', 'Civil Law'),
    (9, 'ARG', 'Argentina', 'South America', 'Civil Law'),
    (10, 'IND', 'India', 'Asia', 'Mixed'),
    (11, 'AUS', 'Australia', 'Oceania', 'Common Law'),
    (12, 'ZAF', 'South Africa', 'Africa', 'Mixed'),
    (13, 'ARE', 'United Arab Emirates', 'Asia', 'Mixed');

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
    (15, 8, 1, 'Yes'), (16, 8, 2, 'No'),
    (17, 9, 1, 'Yes'), (18, 9, 2, 'Yes'),
    (19, 10, 1, 'Yes'), (20, 10, 2, 'No data'),
    (21, 11, 1, 'No'), (22, 11, 2, 'Not applicable'),
    (23, 12, 1, 'Yes'), (24, 12, 2, 'No'),
    (25, 13, 1, 'Yes'), (26, 13, 2, 'Yes');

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

CREATE VIEW data_views.base_court_decisions AS
SELECT id, 'CD-' || code || '-' || id AS cold_id, code AS jurisdictions_alpha_3_code,
       case_rank, 'Sample decision ' || id AS case_citation, case_title,
       left(published, 4) AS date, published AS publication_date_iso
FROM (VALUES
    (1, 'CHE', 10, 'Alpine Turbines v. North Pier Energy', '2025-10-12'),
    (2, 'CAN', 10, 'Harbour Rail v. Cedar Freight', '2025-02-03'),
    (3, 'BRA', 10, 'Serra Coffee v. Horizon Imports', '2024-09-04'),
    (4, 'GBR', 10, 'Wren Shipping v. Beacon Marine', '2023-08-15'),
    (5, 'IND', 10, 'Lotus Textiles v. Meridian Mills', '2022-06-10'),
    (6, 'ARG', 10, 'Plata Grain v. Orchard Trading', '2021-03-17'),
    (7, 'CHE', 7, 'Glacier Optics v. Peak Imaging', '2025-05-23'),
    (8, 'CAN', 6, 'Boreal Timber v. Quay Construction', '2024-11-06'),
    (9, 'BRA', 8, 'Lago Foods v. Sol Logistics', '2024-07-02'),
    (10, 'GBR', 5, 'Bridge Paper v. Reed Press', '2024-06-11'),
    (11, 'IND', 8, 'Monsoon Labs v. Delta Systems', '2024-05-14'),
    (12, 'CHE', 6, 'Summit Tools v. Jura Precision', '2023-07-07'),
    (13, 'CAN', 8, 'Larch Finance v. Bay Leasing', '2023-04-18'),
    (14, 'BRA', 7, 'Porto Export v. Vale Produce', '2023-01-10'),
    (15, 'GBR', 5, 'Elm Insurance v. Green Wharf', '2022-11-22'),
    (16, 'CHE', 8, 'Pine Robotics v. Vale Motors', '2022-09-09'),
    (17, 'CAN', 7, 'Birch Minerals v. Aurora Metals', '2022-04-07'),
    (18, 'BRA', 6, 'Costa Solar v. Azul Power', '2021-09-03'),
    (19, 'CHE', 9, 'Lake Instruments v. Linden Medical', '2021-05-26'),
    (20, 'CAN', 5, 'Polar Networks v. Maple Cable', '2021-01-15'),
    (21, 'CHE', 7, 'Valley Dairy v. Clover Foods', '2020-11-02')
) AS cases(id, code, case_rank, case_title, published);

CREATE VIEW public."_nc_m2m_Jurisdictions_Court_Decisions" AS
SELECT j.id AS "Jurisdictions_id", c.id AS "Court_Decisions_id"
FROM data_views.base_court_decisions c
JOIN data_views.base_jurisdictions j ON j.cold_id = c.jurisdictions_alpha_3_code;

CREATE VIEW data_views.base_domestic_instruments AS
SELECT id, 'DI-' || code || '-' || id AS cold_id, code AS jurisdictions_alpha_3_code,
       year AS date, title AS title_in_english, title AS official_title, abbreviation,
       compatible AS compatible_with_the_hcch_principles
FROM (VALUES
    (1, 'CAN', '2026', 'Digital Sales Act', 'DSA', false),
    (2, 'BRA', '2025', 'Cross-Border Services Code', 'CBSC', false),
    (3, 'IND', '2024', 'Commercial Agreements Act', 'CAA', false),
    (4, 'CHE', '2023', 'International Supply Contracts Act', 'ISCA', true),
    (5, 'ARG', '2022', 'Choice of Law in Trade Code', 'CLTC', true),
    (6, 'AUS', '2021', 'Overseas Transactions Act', 'OTA', true),
    (7, 'ZAF', '2020', 'Commercial Party Autonomy Act', 'CPAA', true),
    (8, 'GBR', '2019', 'International Agency Regulations', 'IAR', true),
    (9, 'CHN', '2018', 'Foreign Contracts Code', 'FCC', true),
    (10, 'ARE', '2017', 'International Commerce Act', 'ICA', true),
    (11, 'USA', '2016', 'Uniform Commercial Agreements Act', 'UCAA', true),
    (12, 'CAN', '2015', 'Governing Law of Contracts Act', 'GLCA', true)
) AS instruments(id, code, year, title, abbreviation, compatible);

CREATE VIEW data_views.domestic_instruments AS
SELECT d.id, j.name AS "Jurisdictions"
FROM data_views.base_domestic_instruments d
JOIN data_views.base_jurisdictions j ON j.cold_id = d.jurisdictions_alpha_3_code;

CREATE VIEW data_views.base_literature
    (id, cold_id, jurisdictions_alpha_3_code, author, title, publication_year, oup_jd_chapter) AS VALUES
    (1, 'L-1', 'CHE', 'Mira Alder', 'Party Autonomy in Switzerland', '2025', false),
    (2, 'L-2', 'ARG', 'Elena Prado', 'Tacit Choice in Argentina', '2024', false),
    (3, 'L-3', 'IND', 'Ravi Grove', 'Public Policy in India', '2023', false);

CREATE VIEW data_views.base_specialists
    (id, cold_id, jurisdictions_alpha_3_code, specialist, affiliation) AS VALUES
    (1, 'SP-1', 'CHE', 'Mira Alder', 'Sample Institute for Comparative Law'),
    (2, 'SP-2', 'ARG', 'Elena Prado', 'Sample Centre for Commercial Law'),
    (3, 'SP-3', 'IND', 'Ravi Grove', 'Sample Institute for Private Law');

CREATE VIEW data_views.base_regional_instruments (id, cold_id, title, abbreviation, date) AS VALUES
    (1, 'RI-1', 'Regulation on the Law Applicable to Contractual Obligations', 'Rome I', '2008'),
    (2, 'RI-2', 'Inter-American Convention on the Law Applicable to International Contracts', 'Mexico Convention', '1994');

CREATE VIEW data_views.base_international_instruments (id, cold_id, name, date) AS VALUES
    (1, 'II-Pri-1', 'HCCH Principles on Choice of Law in International Commercial Contracts', '2015'),
    (2, 'II-Con-2', 'United Nations Convention on Contracts for the International Sale of Goods', '1980');

CREATE VIEW data_views.base_arbitral_awards
    (id, cold_id, jurisdictions_alpha_3_code, case_number, year, seat_town, source) AS VALUES
    (1, 'AA-1', 'CHE', 'SAC 2025/01', '2025', 'Geneva', 'Sample award'),
    (2, 'AA-2', 'CAN', 'NAC 2024/02', '2024', 'Toronto', 'Sample award'),
    (3, 'AA-3', 'CHE', 'SAC 2023/03', '2023', 'Geneva', 'Sample award');

CREATE VIEW data_views.base_arbitral_institutions
    (id, cold_id, jurisdictions_alpha_3_code, institution, abbreviation) AS VALUES
    (1, 'AI-1', 'CHE', 'Summit Arbitration Centre', 'SAC'),
    (2, 'AI-2', 'CAN', 'Northern Arbitration Centre', 'NAC');

CREATE VIEW data_views.base_arbitral_rules
    (id, cold_id, jurisdictions_alpha_3_code, set_of_rules, in_force_from) AS VALUES
    (1, 'AR-1', 'CHE', 'Summit Arbitration Rules', '2022-01-01'),
    (2, 'AR-2', 'CAN', 'Northern Arbitration Rules', '2023-06-01');

CREATE VIEW data_views.sample_records (source_table, record) AS
SELECT 'Court Decisions', to_jsonb(c) FROM data_views.base_court_decisions c
UNION ALL SELECT 'Domestic Instruments', to_jsonb(d) FROM data_views.base_domestic_instruments d
UNION ALL SELECT 'Literature', to_jsonb(l) FROM data_views.base_literature l
UNION ALL SELECT 'Specialists', to_jsonb(s) FROM data_views.base_specialists s
UNION ALL SELECT 'Regional Instruments', to_jsonb(r) FROM data_views.base_regional_instruments r
UNION ALL SELECT 'International Instruments', to_jsonb(i) FROM data_views.base_international_instruments i
UNION ALL SELECT 'Arbitral Awards', to_jsonb(a) FROM data_views.base_arbitral_awards a
UNION ALL SELECT 'Arbitral Institutions', to_jsonb(i) FROM data_views.base_arbitral_institutions i
UNION ALL SELECT 'Arbitral Rules', to_jsonb(r) FROM data_views.base_arbitral_rules r;

CREATE FUNCTION data_views.get_entity_detail(requested_table text, requested_id text)
RETURNS TABLE (source_table text, record_id integer, cold_id text, base_record jsonb, relations jsonb)
LANGUAGE sql STABLE AS $$
    SELECT s.source_table, (s.record->>'id')::integer, s.record->>'cold_id', s.record,
           CASE WHEN j.id IS NULL THEN '{}'::jsonb
                ELSE jsonb_build_object('jurisdictions', jsonb_build_array(j)) END
    FROM data_views.sample_records s
    LEFT JOIN data_views.base_jurisdictions j ON j.cold_id = s.record->>'jurisdictions_alpha_3_code'
    WHERE s.source_table = requested_table AND s.record->>'cold_id' = requested_id
    UNION ALL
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

CREATE TABLE data_views.base_arbitral_provisions (id integer);
CREATE TABLE data_views.base_hcch_answers (id integer);
CREATE TABLE data_views.base_domestic_legal_provisions (jurisdictions_alpha_3_code text);
CREATE TABLE data_views.base_regional_legal_provisions (id integer);
CREATE TABLE data_views.base_international_legal_provisions (id integer);

COMMIT;
