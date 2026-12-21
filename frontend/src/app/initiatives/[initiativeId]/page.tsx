// SDD: REQ-MVP-006, RN-007
import { InitiativeDetail } from "@/features/initiatives/components/initiative-detail";

export default async function InitiativeDetailPage({ params }: { params: Promise<{ initiativeId: string }> }) {
  const { initiativeId } = await params;
  return <InitiativeDetail initiativeId={initiativeId} />;
}