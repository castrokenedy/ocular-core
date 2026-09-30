import { ProblemSection, ClinicalCoreSection, TimelineSection } from "@/pages/landing/components/JourneySections";
import { ViewerSection, RetiSyncSection, OcularAISection } from "@/pages/landing/components/IntelligenceSections";
import {
  DeviceSection,
  WorkflowSection,
  ErpSection,
  EcosystemSection,
} from "@/pages/landing/components/PlatformSections";
import {
  CapacitySection,
  FeaturesSection,
  PrinciplesSection,
  FinalCta,
} from "@/pages/landing/components/ValueSections";

export default function Sections() {
  return (
    <>
      <ProblemSection />
      <ClinicalCoreSection />
      <TimelineSection />
      <ViewerSection />
      <RetiSyncSection />
      <OcularAISection />
      <DeviceSection />
      <WorkflowSection />
      <ErpSection />
      <EcosystemSection />
      <CapacitySection />
      <FeaturesSection />
      <PrinciplesSection />
      <FinalCta />
    </>
  );
}