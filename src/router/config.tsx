import type { RouteObject } from "react-router-dom";
import NotFound from "@/pages/NotFound";
import AppLayout from "@/components/feature/AppLayout";
import PatientPortalLayout from "@/components/feature/PatientPortalLayout";
import Dashboard from "@/pages/dashboard/page";
import Patients from "@/pages/patients/page";
import PatientWorkspace from "@/pages/patients/detail/page";
import WorkQueue from "@/pages/work-queue/page";
import Images from "@/pages/images/page";
import Reports from "@/pages/reports/page";
import ReportEditor from "@/pages/reports/edit/page";
import ReportTemplates from "@/pages/report-templates/page";
import PartnerDoctors from "@/pages/partner-doctors/page";
import SecondOpinion from "@/pages/second-opinion/page";
import SecondOpinionRequest from "@/pages/second-opinion/request/page";
import Devices from "@/pages/devices/page";
import DeviceDetail from "@/pages/devices/detail/page";
import DeviceIntegration from "@/pages/devices/integration/page";
import UnmatchedStudies from "@/pages/devices/unmatched/page";
import Connectors from "@/pages/connectors/page";
import Marketplace from "@/pages/marketplace/page";
import MarketplaceDetail from "@/pages/marketplace/detail/page";
import MarketplaceMyTransactions from "@/pages/marketplace/my/page";
import MarketplaceAnnounce from "@/pages/marketplace/announce/page";
import RetiSync from "@/pages/retisync/page";
import OcularAI from "@/pages/ocular-ai/page";
import Organizations from "@/pages/organizations/page";
import Settings from "@/pages/settings/page";
import Integrations from "@/pages/integrations/page";
import ClinicalViewer from "@/pages/viewer/page";
import ImagingWorkspace from "@/pages/imaging-workspace/page";
import PortalLogin from "@/pages/portal/login/page";
import PortalHome from "@/pages/portal/home/page";
import PortalExams from "@/pages/portal/exams/page";
import PortalReports from "@/pages/portal/reports/page";
import PortalHistory from "@/pages/portal/history/page";
import PortalShares from "@/pages/portal/shares/page";
import PortalRequests from "@/pages/portal/requests/page";
import Landing from "@/pages/landing/page";
import LoginPage from "@/pages/auth/LoginPage";
import SignupPage from "@/pages/auth/SignupPage";

const routes: RouteObject[] = [
  { path: "/", element: <Landing /> },
  { path: "/login", element: <LoginPage /> },
  { path: "/signup", element: <SignupPage /> },
  {
    element: <AppLayout />,
    children: [
      { path: "/dashboard", element: <Dashboard /> },
      { path: "/patients", element: <Patients /> },
      { path: "/patients/:id", element: <PatientWorkspace /> },
      { path: "/patients/:id/imaging", element: <ImagingWorkspace /> },
      { path: "/work-queue", element: <WorkQueue /> },
      { path: "/images", element: <Images /> },
      { path: "/reports", element: <Reports /> },
      { path: "/reports/:id", element: <ReportEditor /> },
      { path: "/report-templates", element: <ReportTemplates /> },
      { path: "/partner-doctors", element: <PartnerDoctors /> },
      { path: "/second-opinion", element: <SecondOpinion /> },
      { path: "/second-opinion/request/:patientId", element: <SecondOpinionRequest /> },
      { path: "/devices", element: <Devices /> },
      { path: "/devices/integration", element: <DeviceIntegration /> },
      { path: "/devices/unmatched", element: <UnmatchedStudies /> },
      { path: "/connectors", element: <Connectors /> },
      { path: "/devices/:id", element: <DeviceDetail /> },
      { path: "/marketplace", element: <Marketplace /> },
      { path: "/marketplace/my", element: <MarketplaceMyTransactions /> },
      { path: "/marketplace/announce/:deviceId", element: <MarketplaceAnnounce /> },
      { path: "/marketplace/:id", element: <MarketplaceDetail /> },
      { path: "/retisync", element: <RetiSync /> },
      { path: "/ocular-ai", element: <OcularAI /> },
      { path: "/organizations", element: <Organizations /> },
      { path: "/settings", element: <Settings /> },
      { path: "/integrations", element: <Integrations /> },
      { path: "/viewer", element: <ClinicalViewer /> },
    ],
  },
  {
    element: <PatientPortalLayout />,
    children: [
      { path: "/portal/home", element: <PortalHome /> },
      { path: "/portal/exams", element: <PortalExams /> },
      { path: "/portal/reports", element: <PortalReports /> },
      { path: "/portal/history", element: <PortalHistory /> },
      { path: "/portal/shares", element: <PortalShares /> },
      { path: "/portal/requests", element: <PortalRequests /> },
    ],
  },
  {
    path: "/portal",
    element: <PortalLogin />,
  },
  {
    path: "*",
    element: <NotFound />,
  },
];

export default routes;