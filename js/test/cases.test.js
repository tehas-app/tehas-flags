import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Flags, MalformedFlags } from "../index.js";

const doc = JSON.parse(readFileSync(new URL("../../cases/cases.json", import.meta.url), "utf8"));
const registry = {
  features: doc.registry.features.map((f) => ({ removal: undefined, ...f })),
  removed: doc.registry.removed,
};

for (const c of doc.cases) {
  test(c.name, () => {
    const build = c.build ?? "release";
    if (c.malformed) {
      assert.throws(() => Flags.fromSetting(c.setting, registry, build),
        (e) => e instanceof MalformedFlags && e.message === c.malformed);
      return;
    }
    const { flags, warnings } = Flags.fromSetting(c.setting, registry, build);
    for (const [name, value] of Object.entries(c.flags)) assert.equal(flags.on(name), value, name);
    assert.deepEqual(flags.set(), c.set);
    assert.deepEqual(warnings, c.warnings);
  });
}

test("a name with no flag is a bug", () => {
  const { flags } = Flags.fromSetting(null, registry);
  assert.throws(() => flags.on("fast-sync"), RangeError);
  assert.throws(() => flags.on("nope"), RangeError);
});

test("a setting's prototype keys are not flags", () => {
  const { warnings } = Flags.fromSetting(JSON.parse('{"__proto__": true}'), registry);
  assert.deepEqual(warnings, ["warning: unknown flag __proto__, ignored"]);
});
