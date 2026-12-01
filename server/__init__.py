"""Workspace Wiki commands over the existing authenticated Files connection."""
import re
from uuid import UUID

from webos_storage.policy import Denied, exact, parts
from webos_storage.team_projects import TEAM_FIELDS, dispatch_project


def read_native_project(db, names, item, ordinal):
    model, = db.execute('SELECT webos_wiki.open_native(%s,%s,%s)', (names, item, ordinal)).fetchone()
    return model


def identifier(value):
    if isinstance(value, str):
        try:
            if str(UUID(value)) == value:
                return value
        except ValueError:
            pass
    raise Denied('Expected a WebOS identifier')


def dispatch(store, principal, request):
    if request.get('resource') != 'workspace-wiki':
        raise Denied('Expected a Workspace Wiki command')
    op = request.get('operation')
    if not isinstance(op, str):
        raise Denied('Expected a procedure or team command')
    if op in TEAM_FIELDS:
        return dispatch_project(store, principal, request, app='workspace-wiki')
    fields = {'procedure-status': (), 'procedure-publish': ('page',),
              'procedure-acknowledge': ('project', 'publication', 'confirmed')}
    if op not in fields:
        raise Denied('Unknown Workspace Wiki command')
    exact(request, ['resource', 'operation', 'business', 'path', 'revision', *fields[op]])
    team = identifier(request['business'])
    path = list(parts(request['path']))
    revision = request['revision']
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f-]{36}\.[1-9][0-9]{0,18}', revision):
        raise Denied('Expected an accepted Files revision')
    identifier(revision.split('.')[0])
    with store.tree(principal) as db:
        if op == 'procedure-status':
            return db.execute('SELECT webos_wiki.procedure_status(%s,%s,%s)', (team, path, revision)).fetchone()[0]
        if op == 'procedure-publish':
            page = request['page']
            if not isinstance(page, str) or not re.fullmatch('[a-z0-9]{1,40}', page):
                raise Denied('Expected a saved page')
            issue, = db.execute('SELECT webos_wiki.publish_procedure(%s,%s,%s,%s)',
                                (team, path, revision, page)).fetchone()
            return {'publication': str(issue)}
        if request['confirmed'] is not True:
            raise Denied('Confirm that you have read this procedure')
        project = identifier(request['project'])
        issue = identifier(request['publication'])
        at, = db.execute('SELECT webos_wiki.acknowledge_procedure(%s,%s,%s,%s,%s)',
                         (team, project, path, revision, issue)).fetchone()
        return {'publication': issue, 'acknowledgedAt': at.isoformat()}
