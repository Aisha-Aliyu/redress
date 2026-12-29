// Cuts the pocket out of cloth and sews a double seam along its edge. It is drawn for every size
// anew, because an SVG that gets stretched would have crooked stitches.

/** @typedef {[x: number, y: number]} Point */

/**
 * A line around all points that takes every corner in a curve.
 * @param {Point[]} points
 * @param {number} radius
 */
function rounded(points, radius) {
  const near = (/** @type {Point} */ [x, y], /** @type {Point} */ [toX, toY]) => {
    const share = Math.min(0.5, radius / Math.hypot(toX - x, toY - y));
    return `${(x + (toX - x) * share).toFixed(1)} ${(y + (toY - y) * share).toFixed(1)}`;
  };
  const corners = points.map((point, k) => {
    const before = points.at(k - 1) ?? point;
    const after = points[(k + 1) % points.length];
    return `${near(point, before)}Q${point.join(" ")} ${near(point, after)}`;
  });
  return `M${corners.join("L")}Z`;
}

/** @param {HTMLElement} cloth an SVG with a mask, the cloth and two threads */
export function sew(cloth) {
  const pocket = /** @type {HTMLElement} */ (cloth.parentElement);
  const [needle, fabric, outer, inner] = cloth.querySelectorAll("path");
  new ResizeObserver(() => {
    const { offsetWidth: width, offsetHeight: height } = pocket;
    const rem = Number.parseFloat(getComputedStyle(document.documentElement).fontSize);
    const drop = Number.parseFloat(getComputedStyle(pocket).getPropertyValue("--drop")) * rem;
    const half = width / 2;
    /** @param {number} gap @param {number} top @returns {Point[]} */
    const shape = (gap, top) => {
      const tip = height - (gap * Math.hypot(half, drop)) / half;
      const side = tip - drop * (1 - gap / half);
      return [
        [gap, top],
        [gap, side],
        [half, tip],
        [width - gap, side],
        [width - gap, top],
      ];
    };
    fabric.setAttribute("d", rounded(shape(0, 0), 26));
    outer.setAttribute("d", rounded(shape(8, 8), 20));
    inner.setAttribute("d", rounded(shape(15, 15), 15));
    needle.setAttribute("d", rounded(shape(12, 12), 18));
  }).observe(pocket);
}
