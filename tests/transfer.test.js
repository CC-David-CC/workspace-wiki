import { describe, it, expect, beforeEach } from 'vitest';
import * as Y from 'yjs';
import { Workspace } from '../src/data/workspace.js';
import { memoryBackend, memoryKv } from '../src/data/backend.js';
import { memoryCache } from '../src/data/cache.js';
import { childrenOf, getPage, addPage, updatePage } from '../src/data/tree.js';
import { cloneSubtree } from '../src/data/transfer.js';
import { listBlocks, insertBlocks } from '../src/data/page.js';
import { listRows } from '../src/data/database.js';
import { deltaText } from '../src/data/richtext.js';
const alice = { username: 'fixture', uuid: 'wiki-fixture' };

describe('moving and copying safely', () => {
  it('duplicates a database row with its values and keeps rows out of moves', async () => {
    const ws = new Workspace({ backend: memoryBackend(), kv: memoryKv(), cache: memoryCache(), user: alice });
    await ws.start();
    const tasks = childrenOf(ws.personal.tree).find((p) => p.title === 'Tasks');
    const db = await ws.personal.doc(tasks.id);
    const [row] = listRows(db);
    const copy = await ws.duplicate(ws.personal, row.id);
    const rows = listRows(db);
    expect(rows.map((r) => r.id)).toEqual([row.id, copy, ...rows.slice(2).map((r) => r.id)]);
    expect(rows[1].values).toEqual(row.values);
    expect(getPage(ws.personal.tree, copy)).toMatchObject({ row: true, parent: tasks.id });
    await expect(ws.moveToSpace(ws.personal, row.id, { tree: null })).rejects.toThrow(/rows stay/);
    // Deleting a row for good removes it from the database too.
    await ws.deleteForever(ws.personal, copy);
    expect(listRows(db).map((r) => r.id)).not.toContain(copy);
  });

  it('copies a page next to a sibling that shares its order key', async () => {
    const tree = new Y.Doc();
    const a = addPage(tree, { id: 'pagea', title: 'A' });
    const b = addPage(tree, { id: 'pageb', title: 'B' });
    updatePage(tree, b, { order: getPage(tree, a).order });
    const space = { tree, doc: async () => new Y.Doc(), putDoc: async () => {} };
    const copy = await cloneSubtree(space, a);
    expect(childrenOf(tree).map((p) => p.id)).toContain(copy);
  });
});
