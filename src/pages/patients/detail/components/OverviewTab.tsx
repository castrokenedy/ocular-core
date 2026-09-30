import QuickAccess from "./QuickAccess";
import ClinicalSummary from "./ClinicalSummary";
import ProgressionChart from "./ProgressionChart";
import Timeline from "./Timeline";
import type { Patient, TimelineEvent } from "@/types/clinical";

interface OverviewTabProps {
  patient: Patient;
  events: TimelineEvent[];
  eventsLoading: boolean;
  eventsError: string | null;
  examsCount: number;
}

export default function OverviewTab({
  patient,
  events,
  eventsLoading,
  eventsError,
  examsCount,
}: OverviewTabProps) {
  return (
    <div className="space-y-4">
      <QuickAccess />
      <ClinicalSummary patient={patient} examsCount={examsCount} />
      <ProgressionChart />
      <Timeline events={events} loading={eventsLoading} error={eventsError} />
    </div>
  );
}