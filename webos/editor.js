import '../src/styles/tokens.css';
import '../src/styles/base.css';
import '../src/styles/components.css';
import '../src/styles/shell.css';
import '../src/styles/page.css';
import '../src/styles/editor.css';
import '../src/styles/database.css';
import {memoryBackend,memoryKv} from '../src/data/backend.js';
import {Workspace} from '../src/data/workspace.js';
import {App} from '../src/ui/app.js';
import {applyTheme} from '../src/ui/prefs.js';
import {makeDoc,Y} from '../src/data/ydoc.js';
import {flushPendingEdits,hasPendingEdits} from '../src/lib/dom.js';
import {editorBytes,projectSnapshot} from './project.js';
import {allPages} from '../src/data/tree.js';
import {listBlocks,pageText} from '../src/data/page.js';
import {sha256Hex} from '../src/lib/hash.js';

const root = document.getElementById('app');
let identity, app, backend, revision=0,clean=0, id;
function invalid() { throw Error('Invalid Workspace Wiki project.'); }

async function load(bytes) {
  const next = memoryBackend(), kv = memoryKv();
  let nextId = crypto.randomUUID();
  const searchText = new Map();
  if (bytes) {
    const data = JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    if (data?.app !== 'workspace-wiki' || ![1,2].includes(data.version) || typeof data.id !== 'string' ||
        !Array.isArray(data.files) || !Array.isArray(data.favorites)) invalid();
    nextId = data.id;
    const assets = new Set();
    const pageIds = new Set(), memberPages = new Set();
    for (const file of data.files) {
      if (typeof file.path !== 'string' || next.files.has(file.path)) invalid();
      const memberPage = /^(?:pages|history)\/([a-z0-9]+)/.exec(file.path);
      if (memberPage) memberPages.add(memberPage[1]);
      const state = editorBytes(data.version,file);
      if (/^assets\/[a-f0-9]{64}$/.test(file.path)) {
        if (file.path !== 'assets/'+await sha256Hex(state)) invalid();
      } else {
        if (!/^(tree|pages\/[a-z0-9]{1,40}(\.c)?|history\/[a-z0-9]{1,40}\/\d+)\.ywk$/.test(file.path)) invalid();
        const doc = makeDoc(state);
        try {
          if (file.path === 'tree.ywk') {
            const pages = allPages(doc);
            const parents = new Map(pages.map((page) => [page.id, page.parent]));
            const checked = new Set();
            for (const page of pages) {
              if (!/^[a-z0-9]{1,40}$/.test(page.id) || page.id === 'tree') invalid();
              pageIds.add(page.id);
              if (page.cover?.asset) assets.add(page.cover.asset);
              const branch = new Set();
              for (let id = page.id; id != null && !checked.has(id); id = parents.get(id)) {
                if (!parents.has(id) || branch.has(id)) invalid();
                branch.add(id);
              }
              for (const id of branch) checked.add(id);
            }
          } else if (!file.path.endsWith('.c.ywk')) {
            for (const block of listBlocks(doc)) if (block.type === 'image' && block.asset) assets.add(block.asset);
            const page = /^pages\/([a-z0-9]{1,40})\.ywk$/.exec(file.path);
            if (page) searchText.set(page[1], pageText(doc, { limit: 20000 }).slice(0, 20000));
          }
        } finally {
          doc.destroy();
        }
      }
      await next.write(file.path,state);
    }
    if ([...assets].some((hash) => !next.files.has('assets/' + hash))) invalid();
    if (!next.files.has('tree.ywk') || data.favorites.some(f=>f?.space !== 'personal' || typeof f.page !== 'string')) invalid();
    if ([...memberPages].some(id => !pageIds.has(id)) || data.favorites.some(f => !pageIds.has(f.page)) ||
        new Set(data.favorites.map(f => f.page)).size !== data.favorites.length) invalid();
    await kv.set('wiki:favorites',data.favorites);
  } else {
    const empty = makeDoc();
    await next.write('tree.ywk',Y.encodeStateAsUpdate(empty));
    empty.destroy();
  }
  const user = {username:identity.displayName,uuid:identity.owner};
  const ws = new Workspace({user,backend:next,kv,collab:null});
  await ws.start();
  if (bytes) ws.seedPersonalSearch(searchText);
  flushPendingEdits();
  app?.destroy();
  backend=next;id=nextId;
  history.replaceState(null,'',location.pathname+location.search+'#home');
  app = new App(root,{ws,user,env:'webos'});
  await app.start();
  revision = clean = 0;
  ws.personal.on('edit',()=>{revision++;});
  ws.on('favorites',()=>{revision++;});
}
window.webosProject = {
  workspace_ready:()=>true,
  async startSession(value) {applyTheme();identity=value;await load(null);},
  async new_project() {await load(null);},
  async import_project(bytes) {await load(bytes);revision++;},
  project_identity:()=>id, project_dirty:()=>revision !== clean || hasPendingEdits(),
  async open_project(name,bytes) {await load(bytes);return true;},
  async project_snapshot() {
    flushPendingEdits();
    await app.ws.personal.ensureSaved();
    const doc = projectSnapshot(id,backend.files,app.ws.favorites);
    return {bytes:new TextEncoder().encode(JSON.stringify(doc)),revision:String(revision)};
  },
  project_saved(value) {clean=Number(value);return clean === revision && !hasPendingEdits();},
  take_file_request:()=>null,
};
