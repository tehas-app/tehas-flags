import test from "node:test";
import assert from "node:assert/strict";
import { Flags } from "../index.js";
import { REGISTRY, FEATURE } from "./example_features.js";

test("the generated registry reads", () => {
  const { flags, warnings } = Flags.fromSetting({ [FEATURE.TELEMETRY]: false }, REGISTRY);
  assert.equal(flags.on(FEATURE.TELEMETRY), false);
  assert.equal(flags.on(FEATURE.FAST_SYNC), true);
  assert.deepEqual(warnings, []);
});
