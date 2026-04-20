"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  Share2,
  FileText,
  Pill,
  MessageSquare,
  Activity,
  Download,
  Mail,
  Printer,
  Check,
  Calendar,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const exportSections = [
  {
    id: "medications",
    title: "Current Medications",
    description: "List of all active prescriptions with dosages",
    icon: Pill,
    items: 3,
  },
  {
    id: "questions",
    title: "Health Questions",
    description: "Recent questions and AI-provided answers",
    icon: MessageSquare,
    items: 4,
  },
  {
    id: "symptoms",
    title: "Symptom Log",
    description: "Recorded symptoms and their severity",
    icon: Activity,
    items: 2,
  },
  {
    id: "vitals",
    title: "Health Metrics",
    description: "Blood pressure, heart rate, blood sugar readings",
    icon: Activity,
    items: 12,
  },
];

export function ShareWithDoctor() {
  const [selectedSections, setSelectedSections] = useState<string[]>(["medications", "questions"]);
  const [dateRange, setDateRange] = useState("30");
  const [isGenerating, setIsGenerating] = useState(false);
  const [isGenerated, setIsGenerated] = useState(false);

  const toggleSection = (id: string) => {
    setSelectedSections((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id]
    );
  };

  const generateReport = () => {
    setIsGenerating(true);
    setTimeout(() => {
      setIsGenerating(false);
      setIsGenerated(true);
    }, 2000);
  };

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-forest mb-2">Share with Doctor</h1>
        <p className="text-muted-foreground">Generate a summary report to share at your next appointment</p>
      </div>

      {!isGenerated ? (
        <>
          {/* Date Range Selection */}
          <div className="bg-white border border-mist rounded-xl p-6 mb-6">
            <div className="flex items-center gap-2 mb-4">
              <Calendar className="w-5 h-5 text-forest" />
              <h3 className="font-medium text-slate">Report Time Period</h3>
            </div>
            <div className="flex flex-wrap gap-2">
              {[
                { value: "7", label: "Last 7 days" },
                { value: "30", label: "Last 30 days" },
                { value: "90", label: "Last 3 months" },
                { value: "180", label: "Last 6 months" },
              ].map((option) => (
                <button
                  key={option.value}
                  onClick={() => setDateRange(option.value)}
                  className={cn(
                    "px-4 py-2 rounded-lg text-sm transition-colors",
                    dateRange === option.value
                      ? "bg-forest text-white"
                      : "bg-foam text-slate hover:bg-mint"
                  )}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          {/* Section Selection */}
          <div className="bg-white border border-mist rounded-xl p-6 mb-6">
            <div className="flex items-center gap-2 mb-4">
              <FileText className="w-5 h-5 text-forest" />
              <h3 className="font-medium text-slate">Select Information to Include</h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {exportSections.map((section) => {
                const Icon = section.icon;
                const isSelected = selectedSections.includes(section.id);
                return (
                  <button
                    key={section.id}
                    onClick={() => toggleSection(section.id)}
                    className={cn(
                      "text-left p-4 rounded-lg border-2 transition-all",
                      isSelected
                        ? "border-forest bg-foam"
                        : "border-mist hover:border-forest/30"
                    )}
                  >
                    <div className="flex items-start gap-3">
                      <div className={cn(
                        "w-10 h-10 rounded-lg flex items-center justify-center",
                        isSelected ? "bg-forest text-white" : "bg-foam text-forest"
                      )}>
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <p className="font-medium text-slate">{section.title}</p>
                          {isSelected && (
                            <div className="w-5 h-5 rounded-full bg-forest flex items-center justify-center">
                              <Check className="w-3 h-3 text-white" />
                            </div>
                          )}
                        </div>
                        <p className="text-sm text-muted-foreground mt-1">{section.description}</p>
                        <p className="text-xs text-forest mt-2">{section.items} items</p>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Generate Button */}
          <div className="flex justify-center">
            <Button
              onClick={generateReport}
              disabled={selectedSections.length === 0 || isGenerating}
              className="bg-forest hover:bg-forest/90 text-white px-8 py-6 text-lg"
            >
              {isGenerating ? (
                <>
                  <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin mr-2" />
                  Generating Report...
                </>
              ) : (
                <>
                  <FileText className="w-5 h-5 mr-2" />
                  Generate Report
                </>
              )}
            </Button>
          </div>
        </>
      ) : (
        /* Report Generated */
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-6"
        >
          <div className="bg-foam border border-mint rounded-xl p-6 text-center">
            <div className="w-16 h-16 rounded-full bg-forest mx-auto mb-4 flex items-center justify-center">
              <Check className="w-8 h-8 text-white" />
            </div>
            <h3 className="text-xl font-medium text-forest mb-2">Report Generated Successfully</h3>
            <p className="text-muted-foreground">
              Your health summary is ready. Choose how you&apos;d like to share it.
            </p>
          </div>

          {/* Report Preview */}
          <div className="bg-white border border-mist rounded-xl p-6">
            <h4 className="font-medium text-slate mb-4">Report Preview</h4>
            <div className="bg-foam rounded-lg p-4 space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-mist">
                <span className="font-medium text-forest">Patient Health Summary</span>
                <span className="text-sm text-muted-foreground">Generated {new Date().toLocaleDateString()}</span>
              </div>
              
              {selectedSections.map((sectionId) => {
                const section = exportSections.find((s) => s.id === sectionId);
                if (!section) return null;
                return (
                  <div key={sectionId} className="flex items-center gap-3">
                    <section.icon className="w-4 h-4 text-forest" />
                    <span className="text-sm text-slate">{section.title}</span>
                    <span className="text-xs text-muted-foreground">({section.items} items)</span>
                  </div>
                );
              })}
              
              <div className="text-xs text-muted-foreground pt-3 border-t border-mist">
                Time period: Last {dateRange} days
              </div>
            </div>
          </div>

          {/* Share Options */}
          <div className="bg-white border border-mist rounded-xl p-6">
            <h4 className="font-medium text-slate mb-4">Share Options</h4>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Button
                variant="outline"
                className="h-auto py-4 border-mist hover:bg-foam flex flex-col items-center gap-2"
              >
                <Download className="w-6 h-6 text-forest" />
                <span className="text-sm">Download PDF</span>
              </Button>
              <Button
                variant="outline"
                className="h-auto py-4 border-mist hover:bg-foam flex flex-col items-center gap-2"
              >
                <Mail className="w-6 h-6 text-forest" />
                <span className="text-sm">Email to Doctor</span>
              </Button>
              <Button
                variant="outline"
                className="h-auto py-4 border-mist hover:bg-foam flex flex-col items-center gap-2"
              >
                <Printer className="w-6 h-6 text-forest" />
                <span className="text-sm">Print Report</span>
              </Button>
            </div>
          </div>

          {/* Start Over */}
          <div className="text-center">
            <Button
              variant="ghost"
              onClick={() => setIsGenerated(false)}
              className="text-forest hover:bg-foam"
            >
              Generate New Report
            </Button>
          </div>
        </motion.div>
      )}
    </div>
  );
}
