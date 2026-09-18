/** Pure timestamp selection: all indexes are into chronological samples. */
export function lowerBound(samples, time) {
  let lo = 0, hi = samples.length;
  while (lo < hi) { const mid = (lo + hi) >>> 1;
    if (samples[mid].timestamp_s < time) lo = mid + 1; else hi = mid; }
  return lo;
}
export function upperBound(samples, time) {
  let lo = 0, hi = samples.length;
  while (lo < hi) { const mid = (lo + hi) >>> 1;
    if (samples[mid].timestamp_s <= time) lo = mid + 1; else hi = mid; }
  return lo;
}
export function nearest(samples, time) {
  if (!samples.length) return -1;
  const next = lowerBound(samples, time);
  if (!next) return 0;
  if (next === samples.length) return next - 1;
  return time - samples[next - 1].timestamp_s <= samples[next].timestamp_s - time ? next - 1 : next;
}
export function selection(samples, time, mode, radius, units, complete = true) {
  let active = nearest(samples, time);
  if (!complete && samples.length && time > samples.at(-1).timestamp_s) active = -1;
  const revealed = upperBound(samples, time);
  if (mode === 'progressive' && active >= revealed) active = revealed - 1;
  let start = 0, end = samples.length;
  if (mode === 'progressive') end = revealed;
  if (mode === 'window') {
    if (units === 'samples') {
      start = active < 0 ? 0 : Math.max(0, active - Math.floor(radius));
      end = active < 0 ? 0 : Math.min(samples.length, active + Math.floor(radius) + 1);
    } else { start = lowerBound(samples, time - radius); end = upperBound(samples, time + radius); }
  }
  return {active, start, end};
}