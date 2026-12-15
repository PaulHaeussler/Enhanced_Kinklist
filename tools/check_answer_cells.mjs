// Self-check for the client-side submission payload builders in
// static/build_list.js.
//
// It loads the real file into a stubbed browser global and proves that a
// submission is built from the answer form's own item ids only: the foreign
// keys below are the ones actually found in submitted results on 2026-09-20
// (a theme preference, a DarkReader blob, a password manager's state, a page
// title), and none of them may reach the payload.
//
// Run: node tools/check_answer_cells.mjs

import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const repoRoot = dirname(dirname(fileURLToPath(import.meta.url)));

// Mimics window.localStorage closely enough for the code under test: stored
// keys are own enumerable properties (so `for (key in localStorage)` sees them
// and nothing else), while the methods are not enumerable.
function fakeStorage(entries) {
    const store = Object.assign({}, entries);
    Object.defineProperties(store, {
        getItem: {
            value: (key) => (Object.prototype.hasOwnProperty.call(store, String(key))
                ? store[String(key)]
                : null),
        },
        setItem: { value: (key, value) => { store[String(key)] = String(value); } },
        removeItem: { value: (key) => { delete store[String(key)]; } },
        length: { get() { return Object.keys(store).length; } },
    });
    return store;
}

const storage = fakeStorage({
    // answers
    '1001': '["8"]',
    '1051': '["2","7"]',
    '1002': '["0","0"]',
    // the questionnaire's metadata
    'meta_name': 'probe',
    'meta_age': '30',
    // browser state that shares this origin's storage
    'dark': 'dark',
    '__darkreader__settings': '{"theme":"dark"}',
    '1password_state': '{}',
    'page_title': 'Enhanced Kinklist - Questions',
    'en-US': 'en-US',
    'meta_vendor_flag': 'something else entirely',
});

globalThis.window = { localStorage: storage, addEventListener: () => {} };
globalThis.localStorage = storage;
globalThis.document = { getElementById: () => null };

vm.runInThisContext(readFileSync(join(repoRoot, 'static', 'build_list.js'), 'utf8'),
                    { filename: 'static/build_list.js' });

// Only a positive integer written as itself is an item id.
assert.deepEqual(answerItemIds(['1001', 1051, 'dark', '1password_state', '0', '-3', '', '10.5']),
                 [1001, 1051]);

// Cells come from the given item ids, never from a storage sweep, and an
// unanswered item contributes no cell at all.
assert.deepEqual(collectAnswerCells([1001, 1051, 1002, 9999]), [
    { id: 1001, val: '["8"]' },
    { id: 1051, val: '["2","7"]' },
    { id: 1002, val: '["0","0"]' },
]);

// Metadata is the form's own fields, by name. A foreign meta_-prefixed key is
// not one of them.
const meta = collectMeta();
assert.deepEqual(meta.map((entry) => entry.id),
                 ['name', 'sex', 'age', 'fap_freq', 'sex_freq', 'body_count']);
assert.equal(meta.find((entry) => entry.id === 'name').val, 'probe');
assert.equal(meta.some((entry) => entry.val === 'something else entirely'), false);

// The ids the one-item-at-a-time pages read from /byid are filtered the same way.
globalThis.fetch = async (url) => {
    assert.equal(url, '/byid');
    return {
        ok: true,
        json: async () => ({ '1001': {}, '1051': {}, '1002': {} }),
    };
};

// /byid is keyed by item id, so the ids arrive in ascending order.
const ids = await fetchAnswerItemIds();
assert.deepEqual(ids, [1001, 1002, 1051]);

const cells = collectAnswerCells(ids);
const submitted = JSON.stringify(cells);
for (const foreign of ['dark', 'darkreader', '1password', 'Enhanced Kinklist - Questions', 'en-US']) {
    assert.equal(submitted.includes(foreign), false, `foreign value reached the payload: ${foreign}`);
}

globalThis.fetch = async () => ({ ok: false, status: 503, json: async () => ({}) });
await assert.rejects(fetchAnswerItemIds(), /Could not load the catalog item ids: 503/);

// The progress counters read the same storage, and must count the form's own
// keys only: "1password_state" is not item 1, and meta_vendor_flag is not a
// metadata field.
assert.equal(isAnswerItemKey('1001'), true);
assert.equal(isAnswerItemKey('1password_state'), false);
assert.equal(isAnswerItemKey('dark'), false);
assert.equal(isAnswerItemKey('0'), false);
assert.equal(isMetaFieldKey('meta_name'), true);
assert.equal(isMetaFieldKey('meta_vendor_flag'), false);
assert.equal(isMetaFieldKey('1001'), false);

const counts = getKinkCounts();
assert.equal(counts.total_kinks, 3);
assert.equal(counts.entered_kinks, 2);
assert.equal(counts.total_fields, 5);
assert.equal(counts.entered_fields, 3);
assert.equal(counts.meta_count, 2);
assert.equal(counts.meta_entered, 2);

console.log('answer cells: all checks passed');
