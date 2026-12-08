import { useEffect } from "react";
import { api } from "../../api/client";
import { browserZone } from "../checkouts/time";

// Members have no time-zone setting: the browser's zone is theirs. It's sent when it differs from what the account
// holds, so reminder emails read in it ("Thursday, January 14 at 4:00 PM EST").
const sent = new Set<string>();

export function useTimeZone(userId: string | undefined, stored: string | null | undefined) {
  useEffect(() => {
    if (!userId) return;
    const zone = browserZone();
    if (!zone || zone === stored || sent.has(`${userId}:${zone}`)) return;
    sent.add(`${userId}:${zone}`);
    void api
      .PUT("/auth/me/time-zone", { body: { time_zone: zone } })
      .catch(() => sent.delete(`${userId}:${zone}`));
  }, [userId, stored]);
}
