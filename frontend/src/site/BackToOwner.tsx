import { useEffect, useState } from "react";
import { Link } from "react-router";

import { authApi } from "../api";
import { ownerReturn } from "../lib/ownerReturn";
import { Icon } from "./Icon";

/** Shown only when this tab came from an owner screen and the owner is still logged in. */
export function BackToOwner() {
  const [path, setPath] = useState<string | null>(null);
  useEffect(() => {
    const from = ownerReturn.get();
    if (!from) return;
    let current = true;
    authApi
      .me()
      .then(() => current && setPath(from))
      .catch(() => undefined); // logged out: no button
    return () => {
      current = false;
    };
  }, []);

  if (!path) return null;
  return (
    <Link className="back-to-owner" to={path}>
      <Icon name="arrow" size={18} /> Back to owner
    </Link>
  );
}
