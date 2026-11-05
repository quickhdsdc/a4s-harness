import { test } from "node:test";
import assert from "node:assert/strict";
import {
  solveArm,
  motionTargets,
  holePoint,
  approach,
} from "../src/services/drillingMotion.mjs";
const rotate = (point, center, angle) => {
  const a = (angle * Math.PI) / 180,
    x = point[0] - center[0],
    y = point[1] - center[1];
  return [
    center[0] + x * Math.cos(a) - y * Math.sin(a),
    center[1] + x * Math.sin(a) + y * Math.cos(a),
  ];
};
test("Both authored robot link chains reach every panel contact point", () => {
  for (let hole = 1; hole <= 12; hole++) {
    const targets = motionTargets(1, hole, 2);
    for (const id of ["r1", "r2"]) {
      const pose = solveArm(id, targets[id]),
        tip = id === "r1" ? [512, 240] : [608, 210];
      const actual = rotate(
        rotate(tip, pose.pivot, pose.elbow),
        pose.base,
        pose.shoulder,
      );
      assert.ok(
        Math.hypot(actual[0] - targets[id][0], actual[1] - targets[id][1]) <
          0.01,
      );
    }
  }
});
test("Drilling has a visible feed stroke, retract withdraws, and selection follows the hole", () => {
  const start = motionTargets(2, 1, 0).r1,
    feed = motionTargets(2, 1, 0.85).r1;
  assert.ok(Math.hypot(start[0] - feed[0], start[1] - feed[1]) > 15);
  assert.deepEqual(feed, holePoint(1));
  const retract = motionTargets(7, 1, 2).r1;
  assert.ok(Math.hypot(retract[0] - feed[0], retract[1] - feed[1]) > 50);
  assert.notDeepEqual(motionTargets(1, 1, 2), motionTargets(1, 12, 2));
});
test("The motion interpolator does not move when its clock is stopped", () => {
  assert.deepEqual(approach([1, 2], [20, 40], 0), [1, 2]);
  const partial = approach([1, 2], [20, 40], 0.05);
  assert.ok(partial[0] > 1 && partial[0] < 20);
  for (const id of ["r1", "r2"])
    for (const target of [
      [0, 0],
      [10000, 10000],
    ]) {
      const pose = solveArm(id, target);
      assert.ok(Number.isFinite(pose.shoulder) && Number.isFinite(pose.elbow));
    }
});
