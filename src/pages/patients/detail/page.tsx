import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import PageHeader from "@/components/feature/PageHeader";
import Card from "@/components/base/Card";
import { useAuth } from "@/hooks/useAuth";
import { usePatient } from "@/hooks/usePatient";
import { usePatientExams } from "@/hooks/usePatientExams";
import { usePatientImages } from "@/hooks/useExamImages";
import { usePatientTimeline } from "@/hooks/usePatientTimeline";
import { useReports } from "@/hooks/useReports";
import PatientHeader from "./components/PatientHeader";
import OverviewTab from "./components/OverviewTab";
import ExamsTab from "./components/ExamsTab";
import ImagesTab from "./components/ImagesTab";
import StudiesTab from "./components/StudiesTab";
import NewExamModal from "./components/NewExamModal";
import UploadImagesModal from "./components/UploadImagesModal";

type Tab = "overview" | "exams" | "images" | "studies";

export default function PatientWorkspace() {
  const { id } = useParams<{ id: string }>();
  const { profile } = useAuth();

  const patientState = usePatient(id);
  const examsState = usePatientExams(id);
  const imagesState = usePatientImages(id);
  const timelineState = usePatientTimeline(id);
  const reportsState = useReports({ patientId: id, pageSize: 100 });

  const [tab, setTab] = useState<Tab>("overview");
  const [showNewExam, setShowNewExam] = useState(false);
  const [uploadExamId, setUploadExamId] = useState<string | null>(null);

  const patient = patientState.data;

  const refreshAll = () => {
    patientState.reload();
    examsState.reload();
    imagesState.reload();
    timelineState.reload();
    reportsState.reload();
  };

  const tabs: { key: Tab; label: string; icon: string }[] = [
    { key: "overview", label: "Visão Geral", icon: "ri-layout-4-line" },
    { key: "exams", label: "Exames", icon: "ri-scan-2-line" },
    { key: "images", label: "Imagens", icon: "ri-image-2-line" },
    { key: "studies", label: "Estudos", icon: "ri-folder-2-line" },
  ];

  // Estrutura carrega antes dos dados (skeleton consistente).
  if (patientState.loading) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader crumbs={[{ label: "Clínico" }, { label: "Pacientes", to: "/patients" }, { label: "…" }]} title="Carregando prontuário…" />
        <div className="mb-6 h-32 animate-pulse rounded-xl bg-background-100" />
        <div className="h-64 animate-pulse rounded-lg bg-background-100" />
      </div>
    );
  }

  if (!patient) {
    return (
      <div className="mx-auto max-w-[1400px]">
        <PageHeader
          crumbs={[{ label: "Clínico" }, { label: "Pacientes", to: "/patients" }, { label: "Não encontrado" }]}
          title="Paciente não encontrado"
        />
        <Card className="flex flex-col items-center justify-center px-5 py-16 text-center">
          <i className="ri-user-unfollow-line mb-3 text-4xl text-foreground-300" />
          <p className="text-sm text-foreground-600">
            O paciente solicitado não existe, foi removido ou você não tem acesso a ele.
          </p>
          <Link
            to="/patients"
            className="mt-5 whitespace-nowrap rounded-md bg-primary-500 px-4 py-2 text-sm font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-arrow-left-line mr-1.5" /> Voltar para pacientes
          </Link>
        </Card>
      </div>
    );
  }

  const physicianName = profile?.full_name || "Médico responsável";

  return (
    <div className="mx-auto max-w-[1400px]">
      <PageHeader
        crumbs={[
          { label: "Clínico" },
          { label: "Pacientes", to: "/patients" },
          { label: patient.name },
        ]}
        title={patient.name}
        subtitle="Área Clínica do Paciente"
      />

      <PatientHeader
        patient={patient}
        onNewExam={() => setShowNewExam(true)}
        onRefresh={refreshAll}
      />

      {/* Tabs */}
      <div className="mb-5 flex items-center gap-1 border-b border-background-200">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`relative -mb-px flex items-center gap-2 whitespace-nowrap px-4 py-3 text-sm font-medium transition-colors ${
              tab === t.key
                ? "border-b-2 border-primary-500 text-primary-700"
                : "text-foreground-500 hover:text-foreground-900"
            }`}
          >
            <i className={`${t.icon} text-base`} />
            {t.label}
          </button>
        ))}
        <div className="ml-auto hidden items-center gap-2 md:flex">
          <Link
            to={`/second-opinion/request/${patient.id}`}
            className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100"
          >
            <i className="ri-user-shared-line mr-1" /> Solicitar Segunda Opinião
          </Link>
          <Link
            to={`/patients/${patient.id}/imaging`}
            className="whitespace-nowrap rounded-md bg-primary-500 px-3 py-1.5 text-xs font-semibold text-background-50 hover:bg-primary-600"
          >
            <i className="ri-focus-3-line mr-1" /> Imaging Workspace
          </Link>
          {examsState.data && examsState.data.length > 0 && (
            <Link
              to={`/viewer?patientId=${patient.id}`}
              className="whitespace-nowrap rounded-md border border-background-200 px-3 py-1.5 text-xs font-medium text-foreground-700 hover:bg-background-100"
            >
              <i className="ri-image-2-line mr-1" /> Abrir Visualizador
            </Link>
          )}
        </div>
      </div>

      {tab === "overview" && (
        <OverviewTab
          patient={patient}
          events={timelineState.data ?? []}
          eventsLoading={timelineState.loading}
          eventsError={timelineState.error}
          examsCount={examsState.data?.length ?? 0}
        />
      )}
      {tab === "exams" && (
        <ExamsTab
          patientId={patient.id}
          patientName={patient.name}
          physicianName={physicianName}
          exams={examsState.data ?? []}
          images={imagesState.data ?? []}
          reports={reportsState.data?.items ?? []}
          loading={examsState.loading}
          error={examsState.error}
          onReload={refreshAll}
          onUploadImages={(examId) => setUploadExamId(examId)}
          onNewExam={() => setShowNewExam(true)}
        />
      )}
      {tab === "images" && (
        <ImagesTab
          patientId={patient.id}
          images={imagesState.data ?? []}
          exams={examsState.data ?? []}
          loading={imagesState.loading}
          error={imagesState.error}
          onUpload={() => setUploadExamId(examsState.data?.[0]?.id ?? "")}
        />
      )}
      {tab === "studies" && (
        <StudiesTab
          patientId={patient.id}
          exams={examsState.data ?? []}
          onReload={refreshAll}
        />
      )}

      <NewExamModal
        open={showNewExam}
        patientId={patient.id}
        patientName={patient.name}
        onClose={() => setShowNewExam(false)}
        onCreated={refreshAll}
      />

      {uploadExamId !== null && (
        <UploadImagesModal
          open
          patientId={patient.id}
          exams={examsState.data ?? []}
          defaultExamId={uploadExamId || undefined}
          onClose={() => setUploadExamId(null)}
          onUploaded={refreshAll}
        />
      )}
    </div>
  );
}