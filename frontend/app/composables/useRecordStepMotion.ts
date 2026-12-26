import { prefersReducedMotion } from "@/utils/reducedMotion";

const LEAVE_MS = 90;
const LEAVE_DISTANCE = 12;
const ENTER_MS = 260;
const ENTER_DISTANCE = 24;

function shifted(distance: number): Keyframe {
  return { opacity: 0, transform: `translateY(${distance}px)` };
}

const AT_REST: Keyframe = { opacity: 1, transform: "none" };

/**
 * Hooks for a `<Transition mode="out-in">` that swaps one record for another.
 * The next record in a list comes up from below and the previous one down from
 * above; a record from elsewhere fades in where it is.
 */
export function useRecordStepMotion(step: () => -1 | 0 | 1) {
  function play(
    element: Element,
    keyframes: Keyframe[],
    options: KeyframeAnimationOptions,
    done: () => void,
  ) {
    if (prefersReducedMotion()) {
      done();
      return;
    }
    element.animate(keyframes, options).finished.then(done, done);
  }

  function leave(element: Element, done: () => void) {
    play(
      element,
      [AT_REST, shifted(-LEAVE_DISTANCE * step())],
      { duration: LEAVE_MS, easing: "ease-in", fill: "forwards" },
      done,
    );
  }

  function enter(element: Element, done: () => void) {
    play(
      element,
      [shifted(ENTER_DISTANCE * step()), AT_REST],
      { duration: ENTER_MS, easing: "cubic-bezier(0.22, 1, 0.36, 1)" },
      done,
    );
  }

  return { enter, leave };
}
