// SDD: REQ-MVP-012
import { InitiativeCanvas } from "@/features/initiatives/components/initiative-canvas";

export default async function InitiativeCanvasPage({ params }: { params: Promise<{ initiativeId: string }> }) {
  const { initiativeId } = await params;
  return <InitiativeCanvas initiativeId={initiativeId} />;
}