import { use } from "react";

import PortalView from "../PortalView";

export default function OrgPortal({ params }: { params: Promise<{ org: string }> }) {
  const { org } = use(params);
  return <PortalView org={org} />;
}
