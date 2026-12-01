import {Y,makeDoc,encodeBase64,decodeBase64} from '../src/data/ydoc.js';
import {allPages,PAGE_FIELDS} from '../src/data/tree.js';
import {listBlocks,BLOCK_TYPES,MAX_INDENT} from '../src/data/page.js';
import {isDatabase,listProps,listRows,listViews,restoreDatabase} from '../src/data/database.js';
import {tableValue} from '../src/data/table.js';

const idPattern=/^[a-z0-9]{1,40}$/;
function check(ok) {
  if (!ok) throw new Error('Invalid Workspace Wiki project.');
}
function fields(value) {check(value && typeof value==='object' && !Array.isArray(value));return Object.entries(value);}
function compareId(a,b) {return a.id<b.id?-1:a.id>b.id?1:0;}
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value==='object') {
    return Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])]));
  }
  return value;
}
function same(a,b) {return JSON.stringify(canonical(a))===JSON.stringify(canonical(b));}

function documentFacts(path,doc) {
  if (path==='tree.ywk') return {path,pages:allPages(doc).sort(compareId)};
  if (path.endsWith('.c.ywk')) {
    const threads=Array.from(doc.getMap('threads'),([id,value])=>({id,...value.toJSON()})).sort(compareId);
    return {path,threads};
  }
  const result={path,blocks:listBlocks(doc)};
  if (isDatabase(doc)) {
    const views=listViews(doc).map(view=>({sorts:[],filters:[],hidden:[],widths:{},...view}));
    result.database={props:listProps(doc),views,rows:listRows(doc)};
  }
  return result;
}

function mapEntries(target,records,fill) {
  check(Array.isArray(records));
  for (const record of records) {
    const {id,...rest}=record;
    check(typeof id==='string' && idPattern.test(id) && !target.has(id));
    const entry=new Y.Map();
    target.set(id,entry);
    fill(entry,rest);
  }
}

function putBlock(entry,block) {
  check(Object.hasOwn(BLOCK_TYPES,block.type) && Number.isInteger(block.indent) && block.indent>=0 && block.indent<=MAX_INDENT);
  check(typeof block.order==='string' && Array.isArray(block.delta));
  for (const [key,value] of fields(block)) {
    if (key==='delta') {
      const text=new Y.Text();
      entry.set('text',text);
      check(value.every(run=>typeof run.insert==='string' && !Object.hasOwn(run,'retain') && !Object.hasOwn(run,'delete')));
      text.applyDelta(value);
    } else if (key==='table') {
      check(Array.isArray(value.rowIds) && Array.isArray(value.colIds) && value.rowIds.length===value.rows.length);
      entry.set('table',tableValue(value,{rowIds:value.rowIds,colIds:value.colIds}));
    } else {
      check(key!=='text');
      entry.set(key,value);
    }
  }
}

function binaryDocument(file) {
  const {path}=file;
  const doc=new Y.Doc();
  try {
    doc.transact(()=>{
      if (path==='tree.ywk') {
        mapEntries(doc.getMap('pages'),file.pages,(entry,page)=>{
          for (const [key,value] of fields(page)) {
            check(PAGE_FIELDS.includes(key));
            entry.set(key,value);
          }
        });
      } else if (path.endsWith('.c.ywk')) {
        mapEntries(doc.getMap('threads'),file.threads,(entry,thread)=>{
          for (const [key,value] of fields(thread)) {
            if (key==='messages') {
              check(Array.isArray(value));
              const messages=new Y.Array();
              entry.set(key,messages);
              messages.push(value.map(message=>new Y.Map(fields(message))));
            } else entry.set(key,value);
          }
        });
      } else {
        mapEntries(doc.getMap('blocks'),file.blocks,putBlock);
        if (file.database) restoreDatabase(doc,file.database);
      }
    });
    check(same(documentFacts(path,doc),file));
    return Y.encodeStateAsUpdate(doc);
  } finally {doc.destroy();}
}

/** Decode a native member into the editor's in-memory representation. */
export function editorBytes(version,file) {
  if (version===1 || file.path.startsWith('assets/')) {
    check(same(Object.keys(file).sort(),['data','path']));
    return decodeBase64(file.data);
  }
  check(version===2);
  return binaryDocument(file);
}

/** Serialize editable facts, preserving the original bytes of embedded assets. */
export function projectSnapshot(id,entries,favorites) {
  const files=[];
  for (const [path,{bytes}] of entries) {
    if (path.startsWith('assets/')) files.push({path,data:encodeBase64(bytes)});
    else {
      const doc=makeDoc(bytes);
      try {files.push(documentFacts(path,doc));} finally {doc.destroy();}
    }
  }
  files.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
  return {app:'workspace-wiki',version:2,id,files,favorites};
}
