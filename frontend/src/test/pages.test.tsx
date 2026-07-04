import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AwsIntegration from "../pages/AwsIntegration";
import ContractDetail from "../pages/ContractDetail";
import Contracts from "../pages/Contracts";
import Dashboard from "../pages/Dashboard";
import QuarantineDetail from "../pages/QuarantineDetail";
import QuarantineInbox from "../pages/QuarantineInbox";
import Reports from "../pages/Reports";

vi.mock("../api/client", () => ({
  getJson: vi.fn(),
  postJson: vi.fn(),
}));

import { getJson } from "../api/client";

const mockedGetJson = vi.mocked(getJson);

function renderWithProviders(ui: ReactNode, route = "/") {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe("frontend pages", () => {
  it("renders dashboard", async () => {
    mockedGetJson.mockImplementation(async (path: string) => {
      if (path === "/api/dashboard/summary") return { total_events: 10, valid_events: 8, quarantined_events: 2, validation_success_rate: 80, active_contracts: 4, top_failing_producer: "order-service", most_common_validation_error: "wrong_type", sqs_quarantine_depth: 2, s3_reports_generated: 3 };
      if (path === "/api/dashboard/trends") return { event_validation_trend: [], producer_quality_trend: [] };
      return [];
    });
    renderWithProviders(<Dashboard />);
    expect(await screen.findByText("Total events today")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
  });

  it("renders contracts page", async () => {
    mockedGetJson.mockResolvedValue([{ event_type: "order_created", active_version: "1.0", owner_team: "orders", compatibility_mode: "backward", versions: [], last_updated: "now" }]);
    renderWithProviders(<Contracts />);
    expect(await screen.findByText("order_created")).toBeInTheDocument();
  });

  it("renders quarantine inbox", async () => {
    mockedGetJson.mockResolvedValue([{ id: "q1", event_type: "order_created", producer: "order-service", severity: "high", status: "open", first_seen_at: "now", last_seen_at: "now", occurrence_count: 2, validation_errors: [{ message: "Amount is wrong" }], affected_consumers: [], sqs_message_id: "m1" }]);
    renderWithProviders(<QuarantineInbox />);
    expect(await screen.findByText("order_created")).toBeInTheDocument();
  });

  it("renders quarantine detail", async () => {
    mockedGetJson.mockResolvedValue({ id: "q1", event_type: "order_created", event_version: "1.0", producer: "order-service", severity: "high", status: "open", plain_english: "Field amount is invalid.", validation_errors_json: [{ field_path: "amount", error_code: "wrong_type", expected: "number", received: "string", suggestion: "Fix type", message: "Field amount is invalid." }], raw_payload_json: { amount: "oops" }, corrected_payload_json: null, affected_consumers: [] });
    renderWithProviders(
      <Routes>
        <Route path="/quarantine/:quarantineId" element={<QuarantineDetail />} />
      </Routes>,
      "/quarantine/q1",
    );
    expect(await screen.findByText("Plain-English Explanation")).toBeInTheDocument();
    expect(screen.getAllByText("Field amount is invalid.").length).toBeGreaterThan(0);
  });

  it("renders reports page", async () => {
    mockedGetJson.mockResolvedValue([{ id: "r1", title: "Quarantine Summary", report_type: "quarantine-summary", format: "html", s3_key: "reports/key.html", generated_at: "now" }]);
    renderWithProviders(<Reports />);
    expect(await screen.findByText("Quarantine Summary")).toBeInTheDocument();
  });

  it("renders aws page", async () => {
    mockedGetJson.mockImplementation(async (path: string) => {
      if (path === "/api/aws/health") return { ok: true, s3: { bucket: "demo-bucket" }, cloudwatch: { namespace: "EventContractGuardian" } };
      return { depth: 3 };
    });
    renderWithProviders(<AwsIntegration />);
    expect(await screen.findByText("LocalStack AWS Status")).toBeInTheDocument();
    expect(screen.getByText("demo-bucket")).toBeInTheDocument();
  });

  it("renders contract detail", async () => {
    mockedGetJson.mockResolvedValue({ event_type: "order_created", owner_team: "orders", description: "Order creation", compatibility_mode: "backward", created_at: "now", updated_at: "now", versions: [{ id: "v1", version: "1.0", status: "active", schema_json: {}, example_valid_payload_json: {}, example_invalid_payload_json: {}, documentation: "doc", created_at: "now", deprecated_at: null }] });
    renderWithProviders(
      <Routes>
        <Route path="/contracts/:eventType" element={<ContractDetail />} />
      </Routes>,
      "/contracts/order_created",
    );
    expect(await screen.findByText("JSON Schema Viewer")).toBeInTheDocument();
  });
});
