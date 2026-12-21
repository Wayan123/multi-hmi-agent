'use strict';
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');
const {strict: assert} = require('node:assert');

// Observable states, independent of the task's implementation.
const lamps = ['Lamp01', 'Lamp02', 'Lamp03', 'Lamp04', 'Lamp05', 'Lamp06'];
const roundTrip = [2, 3, 4, 5, 6, 5, 4, 3, 2, 1];
const sequence = [1, ...Array.from({length: 5}, () => roundTrip).flat()];

function runTask(initialTick = 0) {
  const task = readFileSync(join(__dirname, '..', 'hmi_agent', 'replay.task.js'), 'utf8');
  const tags = Object.seal(Object.fromEntries([['Tick', initialTick], ['Done', 0], ...lamps.map(name => [name, 0])]));
  const context = vm.createContext({$Sim: tags}, {codeGeneration: {strings: false, wasm: false}});
  const tick = new vm.Script('"use strict";\n' + task);
  return () => {
    tick.runInContext(context);
    const active = lamps.flatMap((name, i) => tags[name] ? [i + 1] : []);
    assert.ok(active.length <= 1, 'no overlapping displayed lamps');
    return [active[0] ?? 0, tags.Done];
  };
}

test('start dark, display 51 ordered steps of 10 cycles, then stay off', () => {
  const tick = runTask();
  assert.deepEqual(tick(), [0, 0]);
  for (const lamp of sequence) for (let i = 0; i < 10; ++i) assert.deepEqual(tick(), [lamp, 0]);
  for (let i = 0; i < 100; ++i) assert.deepEqual(tick(), [0, 1]);
});

test('an invalid retained counter cannot drive the display', () => {
  for (const value of [-1, 1.5, 65535]) {
    const tick = runTask(value);
    assert.deepEqual(tick(), [0, 1]);
    assert.deepEqual(tick(), [0, 1]);
  }
});
