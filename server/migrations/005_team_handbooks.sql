BEGIN;
CREATE VIEW webos_wiki.team_edition AS
    SELECT subject AS owner_subject, item, ordinal, project AS document_key FROM webos_wiki.snapshot;
REVOKE ALL ON webos_wiki.team_edition FROM PUBLIC;
INSERT INTO webos_teams.document_format VALUES('workspace-wiki','.workspacewiki','webos_wiki.team_edition'::regclass);
INSERT INTO webos_teams.command VALUES ('workspace-wiki','workspace-wiki.read-project'),('workspace-wiki','workspace-wiki.edit-project');

CREATE OR REPLACE FUNCTION webos_wiki.accept_revision() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE edition bigint;
BEGIN
    IF TG_TABLE_NAME='revision' THEN
        IF NOT EXISTS(SELECT FROM webos_files.location WHERE (subject,id)=(NEW.subject,NEW.id) AND lower(name) LIKE '%.workspacewiki')
           AND NOT EXISTS(SELECT FROM webos_files.preview_item WHERE (subject,id,app)=(NEW.subject,NEW.id,'workspace-wiki'))
           THEN RETURN NEW; END IF;
        IF NEW.actor=NEW.subject THEN
            PERFORM webos_wiki.admit(NEW.subject);
        ELSIF webos_teams.submitted_revision('workspace-wiki',NEW.subject,NEW.id,NEW.ordinal,NEW.actor,NEW.digest) IS DISTINCT FROM true THEN
            RAISE EXCEPTION 'An accepted Wiki contribution is required' USING ERRCODE='42501';
        END IF;
        edition:=NEW.ordinal;
    ELSE
        IF (lower(NEW.name) NOT LIKE '%.workspacewiki' AND NOT EXISTS(SELECT FROM webos_files.preview_item
               WHERE (subject,id,app)=(NEW.subject,NEW.id,'workspace-wiki')))
           OR EXISTS(SELECT FROM webos_files.item WHERE (subject,id)=(NEW.subject,NEW.id) AND directory) THEN RETURN NEW; END IF;
        PERFORM webos_wiki.admit(NEW.subject);
        SELECT max(ordinal) INTO edition FROM webos_files.revision WHERE (subject,id)=(NEW.subject,NEW.id);
    END IF;
    IF edition IS NULL THEN RETURN NEW; END IF;
    PERFORM webos_wiki.import_native(NEW.subject,NEW.id,edition);
    INSERT INTO webos_files.versioned_item VALUES(NEW.subject,NEW.id) ON CONFLICT DO NOTHING;
    INSERT INTO webos_files.preview_item VALUES(NEW.subject,NEW.id,'workspace-wiki') ON CONFLICT DO NOTHING;
    IF NOT EXISTS(SELECT FROM webos_files.preview_item WHERE (subject,id,app)=(NEW.subject,NEW.id,'workspace-wiki')) THEN
        RAISE EXCEPTION 'File belongs to another application' USING ERRCODE='22023';
    END IF;
    RETURN NEW;
EXCEPTION WHEN data_exception OR integrity_constraint_violation OR no_data_found OR too_many_rows THEN
    RAISE EXCEPTION 'Invalid Workspace Wiki project' USING ERRCODE='22023';
END;
$$;
COMMIT;
