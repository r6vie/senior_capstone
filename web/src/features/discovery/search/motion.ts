// The search's springs (system.md, "Motion, everywhere": books land on a spring, stiffness 260, damping 22, with a
// few px of overshoot, settled within about 200ms of landing). CSS can't run a spring, so its curve is sampled into
// a linear() easing over the transition's length; a browser without linear() gets a near curve instead.

/** The position of a spring released from 0 towards 1, at time `t` seconds. */
export function springAt(t: number, stiffness = 260, damping = 22, mass = 1): number {
  const omega = Math.sqrt(stiffness / mass);
  const zeta = damping / (2 * Math.sqrt(stiffness * mass));
  if (zeta >= 1) return 1 - (1 + omega * t) * Math.exp(-omega * t);
  const damped = omega * Math.sqrt(1 - zeta * zeta);
  const envelope = Math.exp(-zeta * omega * t);
  return 1 - envelope * (Math.cos(damped * t) + ((zeta * omega) / damped) * Math.sin(damped * t));
}

/** A linear() easing that follows the spring over `ms`, ending exactly at 1. */
export function springEasing(ms: number, stiffness = 260, damping = 22): string {
  const steps = 24;
  const points: string[] = [];
  for (let step = 0; step <= steps; step++) {
    const value = step === steps ? 1 : springAt(((ms / 1000) * step) / steps, stiffness, damping);
    points.push(value.toFixed(4));
  }
  return `linear(${points.join(", ")})`;
}

/** Overshoots a little and settles, for browsers without linear(). */
const NEAR_SPRING = "cubic-bezier(0.34, 1.3, 0.64, 1)";

let supported: boolean | null = null;
export function spring(ms: number, stiffness?: number, damping?: number): string {
  if (supported === null)
    supported =
      typeof CSS !== "undefined" && Boolean(CSS.supports?.("transition-timing-function", "linear(0, 1)"));
  return supported ? springEasing(ms, stiffness, damping) : NEAR_SPRING;
}
