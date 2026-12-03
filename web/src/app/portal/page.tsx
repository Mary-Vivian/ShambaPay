import PortalView from "./PortalView";

export const metadata = { title: "Farmer statement" };

export default function DefaultPortal() {
  return <PortalView org={process.env.NEXT_PUBLIC_DEFAULT_ORG || "mavuno-fresh"} />;
}
