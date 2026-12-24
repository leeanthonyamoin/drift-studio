import { useSlowRequests } from "./slowRequests";

/** Shown while the server is slow to answer, on the site and the owner screens. */
export function WakingNotice() {
  const slow = useSlowRequests();
  return (
    <div className="waking" role="status">
      {slow && <p>The demo server is waking up. This can take about a minute.</p>}
    </div>
  );
}
