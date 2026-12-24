// Shows an already rendered message a few letters at a time, as if it were being typed.

const LETTERS_PER_SECOND = 75;
/** Long replies go faster, so nobody waits longer than this. */
const LONGEST_MS = 3500;
const STEP_MS = 30;

/**
 * Type out `el`'s content. `onStep` runs after each step (to keep the log scrolled down) and
 * `onDone` once at the end. Returns a function that shows the rest at once.
 */
export function typeOut(el: HTMLElement, onStep: () => void = () => {}, onDone: () => void = () => {}): () => void {
  // Everything stays hidden until the typing reaches it, so list dots don't show early.
  const parts: { node: Text | HTMLElement; text: string; start: number }[] = [];
  let total = 0;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode as Text | HTMLElement;
    const text = node instanceof Text ? node.data : "";
    parts.push({ node, text, start: total });
    total += text.length;
  }
  for (const { node } of parts) {
    if (node instanceof Text) node.data = "";
    else node.hidden = true;
  }

  const duration = Math.min((total / LETTERS_PER_SECOND) * 1000, LONGEST_MS);
  const startedAt = performance.now();
  let next = 0; // the first part not fully shown yet
  let timer = 0;
  let done = false;

  function show(count: number): void {
    for (; next < parts.length; next++) {
      const { node, text, start } = parts[next];
      if (start > count || (start === count && count < total)) return;
      if (node instanceof Text) {
        node.data = text.slice(0, count - start);
        if (count - start < text.length) return;
      } else node.hidden = false;
    }
  }

  function finish(): void {
    if (done) return;
    done = true;
    window.clearInterval(timer);
    show(total);
    onStep();
    onDone();
  }

  function step(): void {
    const passed = performance.now() - startedAt;
    if (passed >= duration) return finish();
    show(Math.floor((passed / duration) * total));
    onStep();
  }

  if (!total || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) finish();
  else timer = window.setInterval(step, STEP_MS); // not requestAnimationFrame, which stops while the page is hidden
  return finish;
}
