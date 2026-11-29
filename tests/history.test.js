import { describe, it, expect, vi, afterEach } from 'vitest';
import * as Y from 'yjs';
import { PersonalSpace } from '../src/data/personal.js';
import { memoryBackend } from '../src/data/backend.js';
import { addPage } from '../src/data/tree.js';
import { insertBlock, listBlocks, setText } from '../src/data/page.js';
import { restoreBlocks } from '../src/ui/history.js';
import { deltaText } from '../src/data/richtext.js';

const texts = (doc) => listBlocks(doc).map((b) => deltaText(b.delta));

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

describe('page history', () => {
  it('keeps the page as opened, then a version every few minutes', async () => {
    const backend = memoryBackend();
    const s = new PersonalSpace({ backend });
    await s.open();
    const id = addPage(s.tree, { title: 'Doc' });
    const doc = await s.doc(id);
    const b = insertBlock(doc, { text: 'first draft' });
    await s.flushAll();
    let versions = await s.listVersions(id);
    expect(versions).toHaveLength(1);
    // Within ten minutes, no new version.
    setText(doc, b, [{ insert: 'second draft' }]);
    await s.flushAll();
    expect(await s.listVersions(id)).toHaveLength(1);
    // Later, the next save keeps another.
    const later = Date.now() + 11 * 60_000;
    vi.spyOn(Date, 'now').mockReturnValue(later);
    setText(doc, b, [{ insert: 'third draft' }]);
    await s.flushAll();
    versions = await s.listVersions(id);
    expect(versions).toHaveLength(2);
    const old = new Y.Doc();
    Y.applyUpdate(old, await s.versionState(id, versions[0]));
    expect(texts(old)).toEqual(['third draft']);
  });

  it('writes distinct manual checkpoints inside the automatic version window', async () => {
    const now = Date.now();
    vi.spyOn(Date, 'now').mockReturnValue(now);
    const backend = memoryBackend();
    const space = new PersonalSpace({ backend });
    await space.open();
    const id = addPage(space.tree, { title: 'Draft' });
    const doc = await space.doc(id);
    const block = insertBlock(doc, { text: 'Before revision' });
    await space.checkpointPage(id);
    setText(doc, block, [{ insert: 'Current revision' }]);
    await Promise.all([space.checkpointPage(id), space.checkpointPage(id)]);
    await space.ensureSaved();
    const versions = await space.listVersions(id);
    expect(new Set(versions.map((version) => version.at)).size).toBe(3);
    const old = new Y.Doc();
    const newer = new Y.Doc();
    Y.applyUpdate(old, await space.versionState(id, versions.at(-1)));
    Y.applyUpdate(newer, await space.versionState(id, versions[0]));
    expect(texts(old)).toEqual(['Before revision']);
    expect(texts(newer)).toEqual(['Current revision']);
    old.destroy();
    newer.destroy();
    space.close();
  });

  it('looks up links from both saved pages and their current edited content', async () => {
    const backend = memoryBackend();
    const space = new PersonalSpace({ backend });
    await space.open();
    const origin = addPage(space.tree, { title: 'Reference manual' });
    const first = addPage(space.tree, { title: 'An office' });
    const second = addPage(space.tree, { title: 'Another office' });
    const doc = await space.doc(origin);
    insertBlock(doc, { type: 'page', page: first });
    const text = insertBlock(doc, { delta: [{ insert: 'See also', attributes: { page: second } }] });
    await space.ensureSaved();
    const unopened = new PersonalSpace({ backend });
    await unopened.open();
    expect(await unopened.pageReferences(origin)).toEqual(new Set([first, second]));
    expect(unopened.hasDoc(origin)).toBe(false);
    setText(doc, text, [{ insert: 'Link removed' }]);
    expect(await space.pageReferences(origin)).toEqual(new Set([first]));
    unopened.close();
    space.close();
  });

  it('restores a version as one edit that can be merged and undone', () => {
    const version = new Y.Doc();
    insertBlock(version, { type: 'h1', text: 'Old title' });
    insertBlock(version, { text: 'old body' });
    const doc = new Y.Doc();
    insertBlock(doc, { text: 'new body' });
    const undo = new Y.UndoManager(doc.getMap('blocks'), { trackedOrigins: new Set(['local']) });
    restoreBlocks(doc, version);
    expect(texts(doc)).toEqual(['Old title', 'old body']);
    // Block ids survive, so comments on them still find them.
    expect(listBlocks(doc).map((b) => b.id)).toEqual(listBlocks(version).map((b) => b.id));
    undo.undo();
    expect(texts(doc)).toEqual(['new body']);
  });
});
