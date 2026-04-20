"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Stethoscope,
  Search,
  Plus,
  X,
  AlertTriangle,
  ChevronRight,
  Clock,
  Activity,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

const commonSymptoms = [
  "Headache",
  "Fatigue",
  "Nausea",
  "Dizziness",
  "Chest pain",
  "Shortness of breath",
  "Fever",
  "Cough",
  "Back pain",
  "Joint pain",
  "Abdominal pain",
  "Muscle aches",
];

const severityLevels = [
  { value: "mild", label: "Mild", description: "Noticeable but not limiting daily activities", color: "bg-confidence-hi" },
  { value: "moderate", label: "Moderate", description: "Affecting some daily activities", color: "bg-amber-caution" },
  { value: "severe", label: "Severe", description: "Significantly limiting daily activities", color: "bg-crimson-alert" },
];

interface SelectedSymptom {
  name: string;
  severity: string;
  duration: string;
}

export function SymptomChecker() {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSymptoms, setSelectedSymptoms] = useState<SelectedSymptom[]>([]);
  const [currentSymptom, setCurrentSymptom] = useState<string | null>(null);
  const [currentSeverity, setCurrentSeverity] = useState<string>("");
  const [currentDuration, setCurrentDuration] = useState<string>("");
  const [showResults, setShowResults] = useState(false);

  const filteredSymptoms = commonSymptoms.filter(
    (s) =>
      s.toLowerCase().includes(searchQuery.toLowerCase()) &&
      !selectedSymptoms.find((sel) => sel.name === s)
  );

  const addSymptom = (symptom: string) => {
    setCurrentSymptom(symptom);
    setCurrentSeverity("");
    setCurrentDuration("");
  };

  const confirmSymptom = () => {
    if (currentSymptom && currentSeverity && currentDuration) {
      setSelectedSymptoms([
        ...selectedSymptoms,
        { name: currentSymptom, severity: currentSeverity, duration: currentDuration },
      ]);
      setCurrentSymptom(null);
      setCurrentSeverity("");
      setCurrentDuration("");
      setSearchQuery("");
    }
  };

  const removeSymptom = (name: string) => {
    setSelectedSymptoms(selectedSymptoms.filter((s) => s.name !== name));
  };

  const analyzeSymptoms = () => {
    setShowResults(true);
  };

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-forest mb-2">Symptom Checker</h1>
        <p className="text-muted-foreground">
          Describe your symptoms to get personalized health information
        </p>
      </div>

      {/* Disclaimer */}
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 mb-6 flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-amber-caution flex-shrink-0 mt-0.5" />
        <p className="text-sm text-amber-800">
          This tool provides general health information and is not a substitute for professional medical advice. 
          If you&apos;re experiencing severe symptoms, please contact your healthcare provider or emergency services immediately.
        </p>
      </div>

      {!showResults ? (
        <>
          {/* Symptom Search */}
          <div className="bg-white border border-mist rounded-xl p-6 mb-6">
            <h3 className="font-medium text-slate mb-4">What symptoms are you experiencing?</h3>
            
            <div className="relative mb-4">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search for a symptom..."
                className="pl-10 border-mist"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              {filteredSymptoms.slice(0, 8).map((symptom) => (
                <button
                  key={symptom}
                  onClick={() => addSymptom(symptom)}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-foam text-forest rounded-full text-sm hover:bg-mint transition-colors"
                >
                  <Plus className="w-3.5 h-3.5" />
                  {symptom}
                </button>
              ))}
            </div>
          </div>

          {/* Symptom Details Modal */}
          <AnimatePresence>
            {currentSymptom && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
                onClick={() => setCurrentSymptom(null)}
              >
                <motion.div
                  initial={{ scale: 0.95 }}
                  animate={{ scale: 1 }}
                  exit={{ scale: 0.95 }}
                  onClick={(e) => e.stopPropagation()}
                  className="bg-white rounded-xl p-6 w-full max-w-md"
                >
                  <h3 className="text-lg font-medium text-slate mb-4">
                    Tell us more about your {currentSymptom.toLowerCase()}
                  </h3>

                  <div className="space-y-4">
                    <div>
                      <label className="text-sm text-muted-foreground block mb-2">How severe is it?</label>
                      <div className="space-y-2">
                        {severityLevels.map((level) => (
                          <button
                            key={level.value}
                            onClick={() => setCurrentSeverity(level.value)}
                            className={cn(
                              "w-full text-left p-3 rounded-lg border transition-all",
                              currentSeverity === level.value
                                ? "border-forest bg-foam"
                                : "border-mist hover:border-forest/50"
                            )}
                          >
                            <div className="flex items-center gap-3">
                              <div className={cn("w-3 h-3 rounded-full", level.color)} />
                              <div>
                                <p className="text-sm font-medium text-slate">{level.label}</p>
                                <p className="text-xs text-muted-foreground">{level.description}</p>
                              </div>
                            </div>
                          </button>
                        ))}
                      </div>
                    </div>

                    <div>
                      <label className="text-sm text-muted-foreground block mb-2">How long have you had this symptom?</label>
                      <div className="grid grid-cols-2 gap-2">
                        {["Less than a day", "1-3 days", "4-7 days", "1-2 weeks", "2-4 weeks", "More than a month"].map((duration) => (
                          <button
                            key={duration}
                            onClick={() => setCurrentDuration(duration)}
                            className={cn(
                              "p-2 text-sm rounded-lg border transition-all",
                              currentDuration === duration
                                ? "border-forest bg-foam text-forest"
                                : "border-mist text-slate hover:border-forest/50"
                            )}
                          >
                            {duration}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 mt-6">
                    <Button
                      variant="outline"
                      onClick={() => setCurrentSymptom(null)}
                      className="flex-1 border-mist"
                    >
                      Cancel
                    </Button>
                    <Button
                      onClick={confirmSymptom}
                      disabled={!currentSeverity || !currentDuration}
                      className="flex-1 bg-forest hover:bg-forest/90 text-white"
                    >
                      Add Symptom
                    </Button>
                  </div>
                </motion.div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Selected Symptoms */}
          {selectedSymptoms.length > 0 && (
            <div className="bg-white border border-mist rounded-xl p-6 mb-6">
              <h3 className="font-medium text-slate mb-4">Your symptoms ({selectedSymptoms.length})</h3>
              <div className="space-y-3">
                {selectedSymptoms.map((symptom, i) => (
                  <motion.div
                    key={symptom.name}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="flex items-center justify-between p-3 bg-foam rounded-lg"
                  >
                    <div className="flex items-center gap-3">
                      <div className={cn(
                        "w-3 h-3 rounded-full",
                        symptom.severity === "mild" && "bg-confidence-hi",
                        symptom.severity === "moderate" && "bg-amber-caution",
                        symptom.severity === "severe" && "bg-crimson-alert"
                      )} />
                      <div>
                        <p className="text-sm font-medium text-slate">{symptom.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {symptom.severity} - {symptom.duration}
                        </p>
                      </div>
                    </div>
                    <button
                      onClick={() => removeSymptom(symptom.name)}
                      className="p-1 text-muted-foreground hover:text-crimson-alert transition-colors"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </motion.div>
                ))}
              </div>

              <Button
                onClick={analyzeSymptoms}
                className="w-full mt-4 bg-forest hover:bg-forest/90 text-white"
              >
                Analyze Symptoms
                <ChevronRight className="w-4 h-4 ml-2" />
              </Button>
            </div>
          )}
        </>
      ) : (
        /* Results */
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-6"
        >
          <div className="bg-white border border-mist rounded-xl p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 rounded-lg bg-foam flex items-center justify-center">
                <Activity className="w-5 h-5 text-forest" />
              </div>
              <div>
                <h3 className="font-medium text-slate">Analysis Complete</h3>
                <p className="text-sm text-muted-foreground">Based on {selectedSymptoms.length} symptoms</p>
              </div>
            </div>

            <div className="space-y-4">
              <div className="p-4 bg-foam rounded-lg">
                <h4 className="font-medium text-slate mb-2">Possible Considerations</h4>
                <p className="text-sm text-muted-foreground leading-relaxed">
                  Based on your symptoms ({selectedSymptoms.map(s => s.name.toLowerCase()).join(", ")}), 
                  here are some things to consider. This information is for educational purposes only.
                </p>
              </div>

              <div className="p-4 border border-forest/20 rounded-lg">
                <h4 className="font-medium text-forest mb-2">Recommended Actions</h4>
                <ul className="space-y-2 text-sm text-slate">
                  <li className="flex items-start gap-2">
                    <Clock className="w-4 h-4 text-forest mt-0.5" />
                    Monitor your symptoms and note any changes
                  </li>
                  <li className="flex items-start gap-2">
                    <Stethoscope className="w-4 h-4 text-forest mt-0.5" />
                    Consider scheduling an appointment with your doctor
                  </li>
                </ul>
              </div>
            </div>

            <div className="flex items-center gap-3 mt-6">
              <Button
                variant="outline"
                onClick={() => {
                  setShowResults(false);
                  setSelectedSymptoms([]);
                }}
                className="flex-1 border-mist"
              >
                Start Over
              </Button>
              <Button className="flex-1 bg-forest hover:bg-forest/90 text-white">
                Share with Doctor
              </Button>
            </div>
          </div>
        </motion.div>
      )}
    </div>
  );
}
