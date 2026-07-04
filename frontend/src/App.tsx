import { Suspense, lazy } from "react";
import { Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Contracts = lazy(() => import("./pages/Contracts"));
const ContractDetail = lazy(() => import("./pages/ContractDetail"));
const RegisterContract = lazy(() => import("./pages/RegisterContract"));
const EventIngestionDemo = lazy(() => import("./pages/EventIngestionDemo"));
const QuarantineInbox = lazy(() => import("./pages/QuarantineInbox"));
const QuarantineDetail = lazy(() => import("./pages/QuarantineDetail"));
const ProducerQuality = lazy(() => import("./pages/ProducerQuality"));
const SchemaCompatibility = lazy(() => import("./pages/SchemaCompatibility"));
const Reports = lazy(() => import("./pages/Reports"));
const AwsIntegration = lazy(() => import("./pages/AwsIntegration"));
const Settings = lazy(() => import("./pages/Settings"));

export default function App() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-slate-950 p-8 text-slate-200">Loading Event Contract Guardian...</div>}>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/contracts" element={<Contracts />} />
          <Route path="/contracts/new" element={<RegisterContract />} />
          <Route path="/contracts/:eventType" element={<ContractDetail />} />
          <Route path="/ingestion" element={<EventIngestionDemo />} />
          <Route path="/quarantine" element={<QuarantineInbox />} />
          <Route path="/quarantine/:quarantineId" element={<QuarantineDetail />} />
          <Route path="/producers" element={<ProducerQuality />} />
          <Route path="/compatibility" element={<SchemaCompatibility />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/aws" element={<AwsIntegration />} />
          <Route path="/settings" element={<Settings />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
