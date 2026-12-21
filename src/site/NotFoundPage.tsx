import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <main id="main" className="page">
      <div className="panel empty">
        <p>That page doesn't exist.</p>
        <Link className="btn" to="/">Go to the home page</Link>
      </div>
    </main>
  );
}
