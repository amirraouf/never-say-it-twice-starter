const assert = require("assert");
const { createUser, listUsers } = require("../api/users");
const { addTodo } = require("../api/todos");

const tests = {
  "createUser assigns ids": () => {
    const a = createUser("ana");
    const b = createUser("ben");
    assert.strictEqual(b.id, a.id + 1);
  },
  "listUsers returns created users": () => assert.ok(listUsers().length >= 2),
  "addTodo starts not done": () => assert.strictEqual(addTodo(1, "milk").done, false),
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); } catch (e) { failed++; console.error("FAIL " + name + ": " + e.message); }
}
console.log(`${Object.keys(tests).length - failed} tests passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
