const vm = require("node:vm");
const assert = require("node:assert/strict");
const origin = "http://127.0.0.1:18094";

async function probe() {
  const response = await fetch(origin);
  assert.equal(response.status, 200);
  const markup = await response.text();
  const script = markup.match(/<script>([\s\S]+)<\/script>/)[1];
  const elements = new Map(["status", "model", "memory", "refresh"].map(id => [id, {}]));
  elements.get("refresh").addEventListener = (name, handler) => {
    assert.equal(name, "click");
    elements.get("refresh").clicked = handler;
  };
  const context = vm.createContext({
    document: { getElementById: id => elements.get(id) },
    fetch: (path, args) => fetch(new URL(path, origin), args),
  });
  await vm.runInContext(script, context);
  await elements.get("refresh").clicked();
  assert.equal(elements.get("status").textContent, "Ready");
  assert.match(elements.get("model").textContent, /Qwen3/);
  assert.match(elements.get("memory").textContent, /GiB/);
  assert.equal(elements.get("refresh").disabled, false);
  console.log(JSON.stringify({live_health_fetch:true,refresh_handler:true,model:elements.get("model").textContent}));
}
probe().catch(error => { console.error(error); process.exitCode = 1; });
