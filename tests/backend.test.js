import { describe, it, expect } from 'vitest';
import { localKv, memoryBackend } from '../src/data/backend.js';

describe('local wiki storage', () => {
  it('lists attachments and page files in a folder', async () => {
    const backend = memoryBackend();
    await backend.write('history/p1/1.ywk', new Uint8Array([1]));
    await backend.write('history/p1/2.ywk', new Uint8Array([2]));
    expect((await backend.list('history/p1')).map(x => x.name).sort()).toEqual(['1.ywk', '2.ywk']);
  });

  it('keeps sandbox settings in localStorage', async () => {
    const kv = localKv('test:');
    await kv.set('a', { b: 1 });
    expect(await kv.get('a')).toEqual({ b: 1 });
    expect(await kv.get('missing')).toBe(null);
  });
});
