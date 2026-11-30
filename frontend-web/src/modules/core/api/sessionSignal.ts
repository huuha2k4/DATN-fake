let epoch = 0;
export const getWebSessionEpoch = () => epoch;
export function announceWebSession(replaced = false) {
  if (replaced) epoch++;
  window.dispatchEvent(new Event('finora:session'));
}
