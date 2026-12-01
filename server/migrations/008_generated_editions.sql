BEGIN;

-- The generated writer records normalized facts before Files records the
-- accepted revision. The deferred reference still requires both at commit.
ALTER TABLE webos_wiki.snapshot ALTER CONSTRAINT snapshot_subject_item_ordinal_fkey
    DEFERRABLE INITIALLY DEFERRED;

-- Use one validator for historical and generated projects.

CREATE FUNCTION webos_wiki.load_native(who text,file_id uuid,edition bigint,doc jsonb) RETURNS bigint
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE s bigint; roots jsonb; f record; p text; bytes bytea; tree_size integer;
BEGIN
    IF (doc->>'app',doc->'version',jsonb_typeof(doc->'id'),jsonb_typeof(doc->'files'),jsonb_typeof(doc->'favorites'))
        IS DISTINCT FROM ('workspace-wiki'::text,'2'::jsonb,'string'::text,'array'::text,'array'::text) THEN
        RAISE EXCEPTION 'Expected an editable Workspace Wiki project' USING ERRCODE='22023';
    END IF;
    SELECT value->'pages' INTO STRICT roots FROM jsonb_array_elements(doc->'files') WHERE value->>'path'='tree.ywk';
    tree_size:=jsonb_array_length(roots);
    INSERT INTO webos_wiki.snapshot(subject,item,ordinal,project) VALUES(who,file_id,edition,doc->>'id') RETURNING snapshot INTO s;
    INSERT INTO webos_wiki.page(snapshot,id,pos,parent,title,kind,sort_key,settings)
        SELECT s,v->>'id',n,v->>'parent',v->>'title',v->>'kind',v->>'order',v-ARRAY['id','parent','title','kind','order']
        FROM jsonb_array_elements(roots) WITH ORDINALITY entries(v,n);
    IF (WITH RECURSIVE reachable(id) AS (
        SELECT id FROM webos_wiki.page WHERE snapshot=s AND parent IS NULL UNION ALL
        SELECT p.id FROM webos_wiki.page p JOIN reachable r ON p.parent=r.id WHERE p.snapshot=s)
        SELECT count(*) FROM reachable)<>tree_size THEN
        RAISE EXCEPTION 'Page tree must be rooted' USING ERRCODE='22023';
    END IF;
    INSERT INTO webos_wiki.favorite SELECT s,v->>'page',n FROM jsonb_array_elements(doc->'favorites') WITH ORDINALITY a(v,n);
    FOR f IN SELECT v,n FROM jsonb_array_elements(doc->'files') WITH ORDINALITY a(v,n) LOOP
        p:=f.v->>'path';
        INSERT INTO webos_wiki.member(snapshot,path,pos) VALUES(s,p,f.n);
        IF p='tree.ywk' THEN CONTINUE;
        ELSIF p LIKE 'assets/%' THEN
            bytes:=decode(f.v->>'data','base64');
            IF substring(p FROM 8) IS DISTINCT FROM encode(sha256(bytes),'hex') THEN
                RAISE EXCEPTION 'Wiki attachment digest differs' USING ERRCODE='22023';
            END IF;
            INSERT INTO webos_files.content(bytes) VALUES(bytes) ON CONFLICT(digest) DO NOTHING;
            INSERT INTO webos_wiki.asset(snapshot,digest) VALUES(s,substring(p FROM 8));
        ELSE
            INSERT INTO webos_wiki.block(snapshot,path,id,pos,sort_key,kind,indent,settings)
                SELECT s,p,b->>'id',n,b->>'order',b->>'type',(b->>'indent')::integer,b-ARRAY['id','order','type','indent','delta','table']
                FROM jsonb_array_elements(f.v->'blocks') WITH ORDINALITY blocks(b,n);
            INSERT INTO webos_wiki.text_run SELECT s,p,b->>'id',n,r->>'insert' FROM jsonb_array_elements(f.v->'blocks') b
                CROSS JOIN LATERAL jsonb_array_elements(b->'delta') WITH ORDINALITY runs(r,n);
            INSERT INTO webos_wiki.run_attribute SELECT s,p,b->>'id',n,a.key,a.value FROM jsonb_array_elements(f.v->'blocks') b
                CROSS JOIN LATERAL jsonb_array_elements(b->'delta') WITH ORDINALITY runs(r,n)
                CROSS JOIN LATERAL jsonb_each(r->'attributes') a;
            PERFORM webos_wiki.import_details(s,p,f.v);
        END IF;
    END LOOP;
    IF EXISTS (SELECT FROM (SELECT settings#>>'{cover,asset}' AS digest FROM webos_wiki.page WHERE snapshot=s
             UNION SELECT settings->>'asset' FROM webos_wiki.block WHERE snapshot=s) needed
        WHERE digest IS NOT NULL AND NOT EXISTS(SELECT FROM webos_wiki.asset a WHERE a.snapshot=s AND a.digest=needed.digest)) THEN
        RAISE EXCEPTION 'Referenced Wiki image is missing' USING ERRCODE='22023';
    END IF;
    IF webos_wiki.export_native(s) IS DISTINCT FROM doc THEN
        RAISE EXCEPTION 'Unsupported or malformed Wiki facts' USING ERRCODE='22023';
    END IF;
    RETURN s;
END;
$$;

CREATE OR REPLACE FUNCTION webos_wiki.import_native(who text,file_id uuid,edition bigint) RETURNS bigint
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE s bigint;
BEGIN
    SELECT k.snapshot INTO s FROM webos_wiki.snapshot k WHERE (k.subject,k.item,k.ordinal)=(who,file_id,edition);
    IF FOUND THEN RETURN s; END IF;
    RETURN webos_wiki.load_native(who,file_id,edition,
        convert_from(webos_files.revision_bytes(who,file_id,edition),'UTF8')::jsonb);
END;
$$;

CREATE FUNCTION webos_wiki.write_edition(who text,file_id uuid,edition bigint,doc jsonb) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog SET jit=off AS $$
BEGIN
    PERFORM webos_wiki.load_native(who,file_id,edition,doc);
EXCEPTION WHEN data_exception OR integrity_constraint_violation OR no_data_found OR too_many_rows THEN
    RAISE EXCEPTION 'Invalid Workspace Wiki project' USING ERRCODE='22023';
END;
$$;

CREATE FUNCTION webos_wiki.read_edition(who text,file_id uuid,edition bigint) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog SET jit=off AS $$
    SELECT webos_wiki.export_native(k.snapshot) FROM webos_wiki.snapshot k
    WHERE (k.subject,k.item,k.ordinal)=(who,file_id,edition)
$$;

CREATE OR REPLACE FUNCTION webos_wiki.accept_revision() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE edition bigint;
BEGIN
    IF TG_TABLE_NAME='revision' THEN
        IF NEW.codec='workspace-wiki/2-json-1' THEN
            IF NEW.actor IS DISTINCT FROM webos_files.active_subject() THEN
                RAISE EXCEPTION 'A signed Wiki contributor is required' USING ERRCODE='42501';
            END IF;
            RETURN NEW;
        END IF;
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
    IF EXISTS(SELECT FROM webos_files.revision r WHERE (r.subject,r.id,r.ordinal)=(NEW.subject,NEW.id,edition)
        AND r.codec IS NOT NULL AND r.codec<>'workspace-wiki/2-json-1') THEN
        RAISE EXCEPTION 'File belongs to another application' USING ERRCODE='22023';
    END IF;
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

INSERT INTO webos_files.project_codec(codec,app,function_schema,writer,reader,preserve_opaque_team_copy)
    VALUES('workspace-wiki/2-json-1','workspace-wiki','webos_wiki','write_edition','read_edition',true);
INSERT INTO webos_files.project_extension VALUES('.workspacewiki','workspace-wiki/2-json-1');
REVOKE ALL ON FUNCTION webos_wiki.load_native(text,uuid,bigint,jsonb),
    webos_wiki.write_edition(text,uuid,bigint,jsonb),webos_wiki.read_edition(text,uuid,bigint) FROM PUBLIC;
COMMIT;
