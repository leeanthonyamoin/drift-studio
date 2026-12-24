import { act, render, screen } from "@testing-library/react";

import { useScrollFade } from "./useScrollFade";

let show: (...els: Element[]) => void;

function setup({ reducedMotion = false } = {}) {
  vi.stubGlobal("matchMedia", () => ({ matches: reducedMotion }));
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: (entries: { target: Element; isIntersecting: boolean }[]) => void) {
        show = (...els) => callback(els.map((target) => ({ target, isIntersecting: true })));
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
}

afterEach(() => vi.unstubAllGlobals());

function Page({ late = false }) {
  useScrollFade();
  return (
    <main className="page">
      <section className="panel">First</section>
      {late && <section className="panel">Late</section>}
    </main>
  );
}

test("a part waits hidden, then fades in once it is in view", () => {
  setup();
  render(<Page />);
  const first = screen.getByText("First");
  expect(first).toHaveAttribute("data-fade", "wait");
  act(() => show(first));
  expect(first).toHaveAttribute("data-fade", "in");
});

test("parts that arrive later fade too, and shown parts don't start over", async () => {
  setup();
  const { rerender } = render(<Page />);
  const first = screen.getByText("First");
  act(() => show(first));
  rerender(<Page late />);
  await vi.waitFor(() => expect(screen.getByText("Late")).toHaveAttribute("data-fade", "wait"));
  expect(first).toHaveAttribute("data-fade", "in");
});

test("nothing is hidden for visitors who ask for less motion", () => {
  setup({ reducedMotion: true });
  render(<Page />);
  expect(screen.getByText("First")).not.toHaveAttribute("data-fade");
});
