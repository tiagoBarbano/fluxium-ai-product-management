// SDD: REQ-MVP-004
import { DiscoverySessionPanel } from "@/features/discovery/components/discovery-session";

export default async function DiscoveryPage({ params }: { params: Promise<{ opportunityId: string }> }) {
  const { opportunityId } = await params;
  return <DiscoverySessionPanel opportunityId={opportunityId} />;
}