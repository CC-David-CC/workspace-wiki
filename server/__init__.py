"""Workspace Wiki commands over the existing authenticated Files connection."""
import base64
import re
from uuid import UUID

from webos_storage.policy import Denied, exact, parts
from webos_storage.team_projects import TEAM_CATALOG_FIELDS, TEAM_FIELDS, dispatch_project


def read_native_project(db, names, item, ordinal):
    model, = db.execute('SELECT webos_wiki.open_native(%s,%s,%s)', (names, item, ordinal)).fetchone()
    return model


MAX_PROJECT_BYTES = 128 * 1024 * 1024
PROJECT_FIELDS = {
    'project-list': ('after',),
    'project-open': ('project','expectedRevision'),
    'project-save': ('project','title','expectedRevision','data'),
}


def identifier(value):
    if isinstance(value, str):
        try:
            if str(UUID(value)) == value:
                return value
        except ValueError:
            pass
    raise Denied('Expected a WebOS identifier')


def project_receipt(row):
    item,title,revision,digest,size = row[:5]
    return {'id':str(item),'title':title,'acceptedRevision':revision,'sha256':digest,'bytes':size}


def project_request(store, principal, request):
    op = request['operation']
    exact(request, ('resource','operation',*PROJECT_FIELDS[op]))
    if op == 'project-list':
        after = request['after']
        with store.tree(principal) as db:
            rows = db.execute('SELECT * FROM webos_wiki.list_projects(%s)',
                              (None if after is None else identifier(after),)).fetchall()
        return {'projects':[project_receipt(row) for row in rows[:64]],'next':str(rows[63][0]) if len(rows)>64 else None}

    project, expected = identifier(request['project']), request['expectedRevision']
    if expected is not None and (not isinstance(expected,str) or
                                 not re.fullmatch(re.escape(project)+r'\.[1-9][0-9]{0,18}',expected)):
        raise Denied('Expected the accepted project revision')
    if op == 'project-open':
        with store.tree(principal) as db:
            row = db.execute('SELECT * FROM webos_wiki.open_project(%s,%s)',(project,expected)).fetchone()
        return {**project_receipt(row),'data':base64.b64encode(row[5]).decode('ascii')}

    title, encoded = request['title'], request['data']
    if not isinstance(title,str) or title != title.strip() or not 1 <= len(title) <= 120:
        raise Denied('Expected a Workspace Wiki project name')
    if not isinstance(encoded,str) or not 0 < len(encoded) <= 4*((MAX_PROJECT_BYTES+2)//3):
        raise Denied('Expected a bounded Workspace Wiki project')
    try:
        data = base64.b64decode(encoded,validate=True)
    except ValueError:
        raise Denied('Invalid Workspace Wiki project encoding') from None
    with store.mutation(principal) as db:
        row = db.execute('SELECT * FROM webos_wiki.save_project(%s,%s,%s,%s)',(project,title,expected,data)).fetchone()
    return project_receipt(row)


def dispatch(store, principal, request):
    if request.get('resource') != 'workspace-wiki':
        raise Denied('Expected a Workspace Wiki command')
    op = request.get('operation')
    if not isinstance(op, str):
        raise Denied('Expected a procedure or team command')
    if op in PROJECT_FIELDS:
        return project_request(store, principal, request)
    if op in TEAM_FIELDS or op in TEAM_CATALOG_FIELDS:
        return dispatch_project(store, principal, request, app='workspace-wiki', catalog_projects=True)
    fields = {'procedure-status': (), 'procedure-publish': ('page',),
              'procedure-acknowledge': ('project', 'publication', 'confirmed')}
    if op not in fields:
        raise Denied('Unknown Workspace Wiki command')
    selector = 'item' if 'item' in request else 'path'
    exact(request, ('resource','operation','business',selector,'revision',*fields[op]))
    team = identifier(request['business'])
    item = identifier(request['item']) if selector == 'item' else None
    path = list(parts(request['path'])) if selector == 'path' else None
    revision = request['revision']
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f-]{36}\.[1-9][0-9]{0,18}', revision):
        raise Denied('Expected an accepted Wiki revision')
    if item is not None and not revision.startswith(item+'.'):
        raise Denied('Expected the selected Wiki revision')
    identifier(revision.split('.')[0])
    with store.tree(principal) as db:
        if op == 'procedure-status':
            return db.execute('SELECT webos_wiki.saved_procedure_status(%s,%s,%s,%s)', (team,path,item,revision)).fetchone()[0]
        if op == 'procedure-publish':
            page = request['page']
            if not isinstance(page, str) or not re.fullmatch('[a-z0-9]{1,40}', page):
                raise Denied('Expected a saved page')
            issue, = db.execute('SELECT webos_wiki.publish_saved_procedure(%s,%s,%s,%s,%s)',
                                (team,path,item,revision,page)).fetchone()
            return {'publication': str(issue)}
        if request['confirmed'] is not True:
            raise Denied('Confirm that you have read this procedure')
        project = identifier(request['project'])
        issue = identifier(request['publication'])
        at, = db.execute('SELECT webos_wiki.acknowledge_saved_procedure(%s,%s,%s,%s,%s,%s)',
                         (team,project,path,item,revision,issue)).fetchone()
        return {'publication': issue, 'acknowledgedAt': at.isoformat()}
