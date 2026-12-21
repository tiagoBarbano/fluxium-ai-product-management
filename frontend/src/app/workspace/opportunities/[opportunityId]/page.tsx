// SDD: REQ-MVP-003
import { OpportunityDetail } from "@/features/opportunities/components/opportunity-detail";

export default async function OpportunityDetailPage({ params }: { params: Promise<{ opportunityId: string }> }) {
  const { opportunityId } = await params;
  return <OpportunityDetail opportunityId={opportunityId} />;
}