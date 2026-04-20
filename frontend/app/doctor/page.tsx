"use client";

import { useState } from "react";
import { DoctorDashboardLayout } from "@/components/dashboards/doctor/layout";
import { ResearchSearch } from "@/components/dashboards/doctor/research-search";
import { SavedCollections } from "@/components/dashboards/doctor/saved-collections";
import { CitationManager } from "@/components/dashboards/doctor/citation-manager";
import { ResearchAnalytics } from "@/components/dashboards/doctor/research-analytics";
import { EvidenceComparison } from "@/components/dashboards/doctor/evidence-comparison";
import { ResearchNotes } from "@/components/dashboards/doctor/research-notes";

type DoctorTab = "search" | "collections" | "citations" | "analytics" | "compare" | "notes";

export default function DoctorDashboard() {
  const [activeTab, setActiveTab] = useState<DoctorTab>("search");

  const renderContent = () => {
    switch (activeTab) {
      case "search":
        return <ResearchSearch />;
      case "collections":
        return <SavedCollections />;
      case "citations":
        return <CitationManager />;
      case "analytics":
        return <ResearchAnalytics />;
      case "compare":
        return <EvidenceComparison />;
      case "notes":
        return <ResearchNotes />;
      default:
        return <ResearchSearch />;
    }
  };

  return (
    <DoctorDashboardLayout activeTab={activeTab} onTabChange={setActiveTab}>
      {renderContent()}
    </DoctorDashboardLayout>
  );
}
