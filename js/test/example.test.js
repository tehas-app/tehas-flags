import test from "node:test";
import assert from "node:assert/strict";
import { Flags } from "../index.js";
import { REGISTRY, FEATURE } from "./example_features.js";

test("the generated registry reads", () => {
  const { flags, warnings } = Flags.fromSetting({ [FEATURE.OPT_IN_EXPORT]: true }, REGISTRY);
  assert.equal(flags.on(FEATURE.OPT_IN_EXPORT), true);
  assert.deepEqual(Object.keys(FEATURE), ["NEW_BOARD", "OPT_IN_EXPORT"]);
  assert.deepEqual(warnings, []);
});
