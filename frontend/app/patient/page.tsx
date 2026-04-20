"use client";

import { useState } from "react";
import { PatientDashboardLayout } from "@/components/dashboards/patient/layout";
import { HealthOverview } from "@/components/dashboards/patient/health-overview";
import { SymptomChecker } from "@/components/dashboards/patient/symptom-checker";
import { MedicationTracker } from "@/components/dashboards/patient/medication-tracker";
import { HealthEducation } from "@/components/dashboards/patient/health-education";
import { QuestionHistory } from "@/components/dashboards/patient/question-history";
import { ShareWithDoctor } from "@/components/dashboards/patient/share-with-doctor";

type PatientTab = "overview" | "symptoms" | "medications" | "education" | "history" | "share";

export default function PatientDashboard() {
  const [activeTab, setActiveTab] = useState<PatientTab>("overview");

  const renderContent = () => {
    switch (activeTab) {
      case "overview":
        return <HealthOverview />;
      case "symptoms":
        return <SymptomChecker />;
      case "medications":
        return <MedicationTracker />;
      case "education":
        return <HealthEducation />;
      case "history":
        return <QuestionHistory />;
      case "share":
        return <ShareWithDoctor />;
      default:
        return <HealthOverview />;
    }
  };

  return (
    <PatientDashboardLayout activeTab={activeTab} onTabChange={setActiveTab}>
      {renderContent()}
    </PatientDashboardLayout>
  );
}
