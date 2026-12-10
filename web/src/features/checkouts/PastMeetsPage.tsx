import { useCallback, useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { api } from "../../api/client";
import { type PageErrorKind, pageErrorKind, requestRef } from "../../api/errors";
import type { components } from "../../api/schema";
import { ErrorPage } from "../../ui/ErrorPage";
import { usePageTitle } from "../../ui/usePageTitle";
import { BACK } from "./CheckoutRoom";
import { PastRow } from "./CheckoutsPage";
import { parseApiDate } from "./time";
import "./Checkout.css";

// Past meets is the last section of Checkouts now (12-07); an old link lands on the whole list.
export function PastMeetsPage() {
  return <Navigate to="/checkouts/past-meets" replace />;
}

type PastMeet = components["schemas"]["PastMeet"];

/** Show all (board CheckoutsPast): the same bay, one shelf per month, newest first. No count. */
export function PastMeetsAll() {
  usePageTitle("Past meets");
  const [past, setPast] = useState<PastMeet[] | null>(null);
  const [failed, setFailed] = useState<{ kind: PageErrorKind; ref: string | null } | null>(null);
  const load = useCallback(() => {
    setFailed(null);
    api
      .GET("/checkouts/past-meets")
      .then(({ data, error, response }) =>
        data ? setPast(data) : setFailed({ kind: pageErrorKind(error, response), ref: requestRef(response) }),
      )
      .catch(() => setFailed({ kind: "offline", ref: null }));
  }, []);
  useEffect(load, [load]);
  if (failed) return <ErrorPage kind={failed.kind} refId={failed.ref} onRetry={load} />;
  const months: [string, PastMeet[]][] = [];
  for (const meet of past ?? []) {
    const met = parseApiDate(meet.met_on);
    const key = met.toLocaleDateString("en-US", { month: "long", year: "numeric" });
    const last = months.at(-1);
    if (last && last[0] === key) last[1].push(meet);
    else months.push([key, [meet]]);
  }
  return (
    <div className="shell-page ix">
      <Link className="cp-back" to="/checkouts">
        {BACK}
        Checkouts
      </Link>
      <h1 className="ix-h">Past meets</h1>
      {past && !past.length && <p className="ix-fail">Nobody yet.</p>}
      {months.map(([key, meets]) => (
        <section key={key} className="pm pm-month-shelf" aria-label={key}>
          <PastRow past={meets} stacked />
        </section>
      ))}
    </div>
  );
}
