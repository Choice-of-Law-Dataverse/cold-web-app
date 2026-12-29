BEGIN;

DO $$
DECLARE
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['cold_read', 'cold_moderation', 'cold_suggestions', 'cold_migrations']
    LOOP
        IF to_regrole(role_name) IS NULL THEN
            EXECUTE format('CREATE ROLE %I LOGIN NOCREATEDB NOCREATEROLE', role_name);
        END IF;
    END LOOP;
END
$$;

GRANT cold_migrations TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;

COMMIT;
