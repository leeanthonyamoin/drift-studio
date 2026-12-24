import { useLayoutEffect } from "react";

/** What fades in. The class timetable stays out, so switching weeks is instant. */
const FADES = [
  ".statement-line",
  ".offer-list li",
  ".about-copy",
  ".studio-copy",
  ".studio-frame",
  ".story > div",
  ".story-photo",
  ".gallery figure",
  ".page .panel",
].join(",");

/** Delay between items that come into view together, and the most items that wait their turn. */
const STEP_MS = 110;
const MAX_STEPS = 5;

/**
 * Fade parts of the public pages in the first time they scroll into view (styles: [data-fade] in site.css).
 * Nothing is hidden for visitors who ask for less motion, or in a browser without IntersectionObserver.
 */
export function useScrollFade(): void {
  useLayoutEffect(() => {
    if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const seen = new WeakSet<Element>();
    const onView = new IntersectionObserver(
      (entries) => {
        entries
          .filter((e) => e.isIntersecting)
          .forEach(({ target }, i) => {
            onView.unobserve(target);
            (target as HTMLElement).style.setProperty("--fade-delay", `${Math.min(i, MAX_STEPS) * STEP_MS}ms`);
            target.setAttribute("data-fade", "in");
          });
      },
      { rootMargin: "0px 0px -10% 0px" },
    );

    const hideNew = () => {
      for (const el of document.querySelectorAll(FADES)) {
        if (seen.has(el)) continue;
        seen.add(el);
        el.setAttribute("data-fade", "wait");
        onView.observe(el);
      }
    };
    hideNew();
    // Pages change and data arrives later: catch those parts before they are painted.
    const onChange = new MutationObserver(hideNew);
    onChange.observe(document.body, { childList: true, subtree: true });

    return () => {
      onChange.disconnect();
      onView.disconnect();
      document.querySelectorAll("[data-fade]").forEach((el) => el.removeAttribute("data-fade"));
    };
  }, []);
}
