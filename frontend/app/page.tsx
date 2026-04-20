"use client";

import { useState } from "react";
import { Menu } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Navbar } from "@/components/medical-qa/navbar";
import { HeroSection } from "@/components/medical-qa/hero-section";
import { AgentPipeline } from "@/components/medical-qa/agent-pipeline";
import { AnswerPanel } from "@/components/medical-qa/answer-panel";
import { HistorySidebar } from "@/components/medical-qa/history-sidebar";
import { DashboardModal } from "@/components/medical-qa/dashboard-modal";
import { DocsModal } from "@/components/medical-qa/docs-modal";
import { StatusModal } from "@/components/medical-qa/status-modal";
import { useMedicalQASimulation } from "@/hooks/use-medical-qa-simulation";

export default function MedicalQAPage() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [selectedHistoryId, setSelectedHistoryId] = useState<string>();
  const [isDashboardOpen, setIsDashboardOpen] = useState(false);
  const [isDocsOpen, setIsDocsOpen] = useState(false);
  const [isStatusOpen, setIsStatusOpen] = useState(false);

  const {
    agents,
    progress,
    isProcessing,
    showPipeline,
    showAnswer,
    result,
    history,
    currentQuery,
    isApiConnected,
    apiHealth,
    lastHealthCheckAt,
    submitQuery,
    cancelQuery,
    reset,
    loadHistoryItem,
    deleteHistoryItem,
    clearHistory,
  } = useMedicalQASimulation();

  return (
    <div className="min-h-screen bg-background">
      <Navbar 
        isApiConnected={isApiConnected}
        onOpenDashboard={() => setIsDashboardOpen(true)}
        onOpenDocs={() => setIsDocsOpen(true)}
        onOpenStatus={() => setIsStatusOpen(true)}
      />

      {/* History toggle button */}
      <Button
        variant="outline"
        size="icon"
        className="fixed left-4 top-20 z-30 bg-white shadow-md hover:bg-foam"
        onClick={() => setIsSidebarOpen(true)}
        aria-label="Open history sidebar"
      >
        <Menu className="w-4 h-4" />
      </Button>

      {/* History Sidebar */}
      <HistorySidebar
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
        history={history}
        selectedId={selectedHistoryId}
        onSelectItem={(item) => {
          setSelectedHistoryId(item.id);
          loadHistoryItem(item);
          setIsSidebarOpen(false);
        }}
        onDeleteItem={deleteHistoryItem}
        onClearHistory={clearHistory}
      />

      {/* Main Content */}
      <main className="relative">
        {/* Hero Section */}
        <HeroSection onSubmit={submitQuery} onCancel={cancelQuery} isLoading={isProcessing} />

        {/* Agent Pipeline */}
        <AgentPipeline
          agents={agents}
          progress={progress}
          isVisible={showPipeline}
        />

        {/* Answer Panel */}
        <AnswerPanel
          result={result}
          isVisible={showAnswer}
          onReset={reset}
          currentQuery={currentQuery}
          onSubmitSuggestion={submitQuery}
        />
      </main>

      {/* Modals */}
      <DashboardModal
        isOpen={isDashboardOpen}
        onClose={() => setIsDashboardOpen(false)}
        history={history}
      />
      <DocsModal
        isOpen={isDocsOpen}
        onClose={() => setIsDocsOpen(false)}
      />
      <StatusModal
        isOpen={isStatusOpen}
        onClose={() => setIsStatusOpen(false)}
        isApiConnected={isApiConnected}
        health={apiHealth}
        lastCheckedAt={lastHealthCheckAt}
      />
    </div>
  );
}
