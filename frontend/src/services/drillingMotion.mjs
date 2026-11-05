// Authored 2D schematic motion. Coordinates belong to the SVG, not robot calibration.
const geometry = {
  r1: { base: [272, 250], elbow: [217, 169], tip: [512, 240], branch: -1 },
  r2: { base: [774, 246], elbow: [808, 165], tip: [608, 210], branch: 1 },
};
const angle = (x, y) => Math.atan2(y, x);
const degrees = (value) => (value * 180) / Math.PI;
const wrap = (value) => ((value + 540) % 360) - 180;
export function solveArm(id, target) {
  const { base, elbow, tip, branch } = geometry[id];
  const a = Math.hypot(elbow[0] - base[0], elbow[1] - base[1]);
  const b = Math.hypot(tip[0] - elbow[0], tip[1] - elbow[1]);
  const dx = target[0] - base[0],
    dy = target[1] - base[1];
  const distance = Math.min(
    a + b - 0.001,
    Math.max(Math.abs(a - b) + 0.001, Math.hypot(dx, dy)),
  );
  const shoulder =
    angle(dx, dy) +
    branch *
      Math.acos(
        Math.max(
          -1,
          Math.min(
            1,
            (a * a + distance * distance - b * b) / (2 * a * distance),
          ),
        ),
      );
  const joint = [
    base[0] + a * Math.cos(shoulder),
    base[1] + a * Math.sin(shoulder),
  ];
  const direction = angle(dx, dy),
    goal = [
      base[0] + distance * Math.cos(direction),
      base[1] + distance * Math.sin(direction),
    ];
  const wrist = angle(goal[0] - joint[0], goal[1] - joint[1]);
  const q1 = wrap(
    degrees(shoulder - angle(elbow[0] - base[0], elbow[1] - base[1])),
  );
  const q2 = wrap(
    degrees(wrist - angle(tip[0] - elbow[0], tip[1] - elbow[1])) - q1,
  );
  return { shoulder: q1, elbow: q2, base, pivot: elbow };
}
export function holePoint(id) {
  const index = Math.max(0, Math.min(11, Number(id) - 1));
  return [
    514 + (index % 3) * 38,
    166 + Math.floor(index / 3) * 41 - (index % 3) * 9,
  ];
}
export function motionTargets(step, hole, elapsed) {
  const [x, y] = holePoint(hole),
    wave = (1 - Math.cos((elapsed * Math.PI * 2) / 1.7)) / 2;
  const withdrawal =
    step === 0
      ? 70 * (1 - Math.min(1, elapsed / 1.6))
      : step === 2
        ? 20 * (1 - wave)
        : step === 3
          ? 10 * (1 - wave)
          : step === 4
            ? 50
            : step === 5
              ? 4 * (1 + Math.sin(elapsed * 75))
              : step >= 6
                ? 65 * Math.min(1, elapsed / 1.5)
                : 0;
  return {
    r1: [x - withdrawal * 0.9, y - withdrawal * 0.43],
    r2: [x + 28 + withdrawal * 0.7, y - 12 - withdrawal * 0.35],
  };
}
export function approach(current, target, seconds) {
  const blend = 1 - Math.exp(-Math.max(0, seconds) * 7);
  return [
    current[0] + (target[0] - current[0]) * blend,
    current[1] + (target[1] - current[1]) * blend,
  ];
}
export function parkedTargets() {
  return { r1: [440, 216], r2: [672, 180] };
}
