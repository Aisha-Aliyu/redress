// Tells the style sheet when something comes into sight, so it only starts to move then.

export const calm = matchMedia("(prefers-reduced-motion: reduce)");

/** @param {Element} element @param {number} share @param {() => void} act */
export function onSight(element, share, act) {
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some(({ isIntersecting }) => isIntersecting)) return;
      observer.disconnect();
      act();
    },
    { threshold: share },
  );
  observer.observe(element);
}

/** @param {Iterable<Element>} elements */
export function watch(elements) {
  document.documentElement.classList.add("moves");
  for (const element of elements) onSight(element, 0.12, () => element.classList.add("seen"));
}
