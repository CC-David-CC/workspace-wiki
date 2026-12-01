BEGIN;
CREATE SCHEMA webos_wiki;
CREATE DOMAIN webos_wiki.local_id AS text COLLATE "C" CHECK(VALUE ~ '^[a-z0-9]{1,40}$');
CREATE TABLE webos_wiki.snapshot (
    snapshot bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject text NOT NULL, item uuid NOT NULL, ordinal bigint NOT NULL,
    project text NOT NULL CHECK(length(project) BETWEEN 1 AND 128),
    UNIQUE(subject,item,ordinal),
    FOREIGN KEY(subject,item,ordinal) REFERENCES webos_files.revision
);
CREATE FUNCTION webos_wiki.scalar_fields(v jsonb,names text[]) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
    SELECT jsonb_typeof(v)='object' AND v-names='{}' AND NOT EXISTS (
        SELECT FROM jsonb_each(v) WHERE jsonb_typeof(value) IN ('array','object'));
$$;
CREATE FUNCTION webos_wiki.types_match(v jsonb,types jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
    SELECT jsonb_typeof(v)='object' AND NOT EXISTS (SELECT FROM jsonb_each(v) f WHERE
        NOT types ? f.key OR (f.value<>'null' AND jsonb_typeof(f.value)<>types->>f.key));
$$;
CREATE TABLE webos_wiki.page (
    snapshot bigint REFERENCES webos_wiki.snapshot, id webos_wiki.local_id CHECK(id<>'tree'),
    pos integer NOT NULL CHECK(pos>0), parent webos_wiki.local_id, title text NOT NULL,
    kind text NOT NULL CHECK(kind IN ('page','database')), sort_key text NOT NULL,
    settings jsonb NOT NULL CHECK(webos_wiki.scalar_fields(settings-ARRAY['icon','cover'],
       ARRAY['created','createdBy','updated','updatedBy','trashed','trashedBy','row','fullWidth','smallText','locked'])),
    CHECK (settings->'cover' IS NULL OR settings->'cover'='null' OR webos_wiki.scalar_fields(settings->'cover',ARRAY['asset','color'])),
    CHECK (settings->'icon' IS NULL OR settings->'icon'='null' OR webos_wiki.scalar_fields(settings->'icon',ARRAY['name','color'])),
    CHECK (webos_wiki.types_match(settings,'{"created":"number","updated":"number","trashed":"number","createdBy":"string","updatedBy":"string","trashedBy":"string","row":"boolean","fullWidth":"boolean","smallText":"boolean","locked":"boolean","icon":"object","cover":"object"}')),
    CHECK (settings->'cover' IS NULL OR settings->'cover'='null' OR
        (webos_wiki.types_match(settings->'cover','{"asset":"string","color":"string"}') AND (settings->'cover' ? 'asset')<>(settings->'cover' ? 'color'))),
    CHECK (settings->'icon' IS NULL OR settings->'icon'='null' OR webos_wiki.types_match(settings->'icon','{"name":"string","color":"string"}')),
    PRIMARY KEY(snapshot,id), UNIQUE(snapshot,pos), FOREIGN KEY(snapshot,parent) REFERENCES webos_wiki.page
);
CREATE INDEX wiki_children ON webos_wiki.page(snapshot,parent);
CREATE TABLE webos_wiki.member (
    snapshot bigint REFERENCES webos_wiki.snapshot, path text COLLATE "C", pos integer NOT NULL CHECK(pos>0),
    page webos_wiki.local_id GENERATED ALWAYS AS (substring(path FROM '^(?:pages|history)/([a-z0-9]+)')) STORED,
    CHECK(path='tree.ywk' OR path ~ '^pages/[a-z0-9]{1,40}(\.c)?\.ywk$' OR path ~ '^history/[a-z0-9]{1,40}/[1-9][0-9]{0,15}\.ywk$'
          OR path ~ '^assets/[a-f0-9]{64}$'),
    PRIMARY KEY(snapshot,path), UNIQUE(snapshot,pos), FOREIGN KEY(snapshot,page) REFERENCES webos_wiki.page
);
CREATE TABLE webos_wiki.asset (
    snapshot bigint, digest text REFERENCES webos_files.content,
    path text GENERATED ALWAYS AS ('assets/'||digest) STORED,
    PRIMARY KEY(snapshot,digest), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.member
);
CREATE TABLE webos_wiki.favorite (
    snapshot bigint, page webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    PRIMARY KEY(snapshot,page), UNIQUE(snapshot,pos), FOREIGN KEY(snapshot,page) REFERENCES webos_wiki.page
);
CREATE TABLE webos_wiki.block (
    snapshot bigint, path text COLLATE "C" CHECK(path ~ '^(pages/[a-z0-9]+|history/[a-z0-9]+/[0-9]+)\.ywk$'),
    id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0), sort_key text NOT NULL,
    kind text NOT NULL CHECK(kind IN ('paragraph','h1','h2','h3','bulleted','numbered','todo','toggle','quote','callout','code','divider','image','bookmark','page','table')),
    indent integer NOT NULL CHECK(indent BETWEEN 0 AND 6),
    settings jsonb NOT NULL CHECK(webos_wiki.scalar_fields(settings,ARRAY['checked','collapsed','language','icon','asset','url','caption','width','page','name','color','bg'])),
    CHECK(webos_wiki.types_match(settings,'{"checked":"boolean","collapsed":"boolean","language":"string","icon":"string","asset":"string","url":"string","caption":"string","width":"number","page":"string","name":"string","color":"string","bg":"string"}')),
    PRIMARY KEY(snapshot,path,id), UNIQUE(snapshot,path,pos), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.member
);
CREATE TABLE webos_wiki.text_run (
    snapshot bigint, path text COLLATE "C", block webos_wiki.local_id,
    pos integer CHECK(pos>0), content text NOT NULL CHECK(content<>''),
    PRIMARY KEY(snapshot,path,block,pos), FOREIGN KEY(snapshot,path,block) REFERENCES webos_wiki.block
);
-- A formatting mark or link qualifies one run in one version of a particular block.
CREATE TABLE webos_wiki.run_attribute (
    snapshot bigint, path text COLLATE "C", block webos_wiki.local_id, run integer,
    name text CHECK(name IN ('bold','italic','underline','strike','code','page','link','color','bg')),
    value jsonb NOT NULL,
    CHECK(CASE WHEN name IN ('bold','italic','underline','strike','code') THEN value='true'
          ELSE jsonb_typeof(value)='string' END),
    CHECK(name<>'page' OR (value#>>'{}') ~ '^[a-z0-9]{1,40}$'),
    PRIMARY KEY(snapshot,path,block,run,name), FOREIGN KEY(snapshot,path,block,run) REFERENCES webos_wiki.text_run
);
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA webos_wiki FROM PUBLIC;
COMMIT;
