"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  Pill,
  Plus,
  Clock,
  CheckCircle,
  AlertCircle,
  Calendar,
  Bell,
  Info,
  ChevronDown,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface Medication {
  id: string;
  name: string;
  dosage: string;
  frequency: string;
  times: string[];
  purpose: string;
  instructions: string;
  refillDate: Date;
  color: string;
}

const mockMedications: Medication[] = [
  {
    id: "1",
    name: "Metformin",
    dosage: "500mg",
    frequency: "Twice daily",
    times: ["8:00 AM", "6:00 PM"],
    purpose: "Blood sugar control",
    instructions: "Take with food to reduce stomach upset",
    refillDate: new Date("2024-04-01"),
    color: "#4CAF7D",
  },
  {
    id: "2",
    name: "Lisinopril",
    dosage: "10mg",
    frequency: "Once daily",
    times: ["8:00 AM"],
    purpose: "Blood pressure control",
    instructions: "Take at the same time each day",
    refillDate: new Date("2024-03-25"),
    color: "#2980B9",
  },
  {
    id: "3",
    name: "Atorvastatin",
    dosage: "20mg",
    frequency: "Once daily",
    times: ["9:00 PM"],
    purpose: "Cholesterol management",
    instructions: "Best taken in the evening",
    refillDate: new Date("2024-04-15"),
    color: "#E8A317",
  },
];

const todaySchedule = [
  { time: "8:00 AM", medications: ["Metformin 500mg", "Lisinopril 10mg"], taken: true },
  { time: "6:00 PM", medications: ["Metformin 500mg"], taken: false },
  { time: "9:00 PM", medications: ["Atorvastatin 20mg"], taken: false },
];

export function MedicationTracker() {
  const [medications] = useState(mockMedications);
  const [schedule, setSchedule] = useState(todaySchedule);
  const [expandedMed, setExpandedMed] = useState<string | null>(null);

  const markAsTaken = (time: string) => {
    setSchedule((prev) =>
      prev.map((s) => (s.time === time ? { ...s, taken: true } : s))
    );
  };

  const totalDoses = schedule.reduce((acc, s) => acc + s.medications.length, 0);
  const takenDoses = schedule.filter((s) => s.taken).reduce((acc, s) => acc + s.medications.length, 0);
  const adherenceRate = Math.round((takenDoses / totalDoses) * 100);

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-forest mb-2">Medications</h1>
          <p className="text-muted-foreground">Track and manage your prescriptions</p>
        </div>
        <Button className="bg-forest hover:bg-forest/90 text-white">
          <Plus className="w-4 h-4 mr-2" />
          Add Medication
        </Button>
      </div>

      {/* Adherence Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="bg-white border border-mist rounded-xl p-5">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-foam flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-forest" />
            </div>
            <span className="text-sm text-muted-foreground">Today&apos;s Progress</span>
          </div>
          <p className="text-3xl font-semibold text-slate">
            {takenDoses}/{totalDoses}
          </p>
          <div className="mt-2 h-2 bg-foam rounded-full overflow-hidden">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${adherenceRate}%` }}
              className="h-full bg-forest rounded-full"
            />
          </div>
        </div>

        <div className="bg-white border border-mist rounded-xl p-5">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-foam flex items-center justify-center">
              <Pill className="w-5 h-5 text-forest" />
            </div>
            <span className="text-sm text-muted-foreground">Active Medications</span>
          </div>
          <p className="text-3xl font-semibold text-slate">{medications.length}</p>
          <p className="text-sm text-muted-foreground mt-1">prescriptions</p>
        </div>

        <div className="bg-white border border-mist rounded-xl p-5">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-10 h-10 rounded-lg bg-amber-50 flex items-center justify-center">
              <AlertCircle className="w-5 h-5 text-amber-caution" />
            </div>
            <span className="text-sm text-muted-foreground">Refills Needed</span>
          </div>
          <p className="text-3xl font-semibold text-slate">1</p>
          <p className="text-sm text-amber-caution mt-1">within 7 days</p>
        </div>
      </div>

      {/* Today's Schedule */}
      <div className="bg-white border border-mist rounded-xl p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Clock className="w-5 h-5 text-forest" />
          <h3 className="font-medium text-slate">Today&apos;s Schedule</h3>
        </div>

        <div className="space-y-3">
          {schedule.map((slot, i) => (
            <div
              key={slot.time}
              className={cn(
                "flex items-center justify-between p-4 rounded-lg",
                slot.taken ? "bg-foam" : "bg-amber-50"
              )}
            >
              <div className="flex items-center gap-4">
                <div className={cn(
                  "w-12 text-center",
                  slot.taken ? "text-forest" : "text-amber-caution"
                )}>
                  <p className="text-sm font-medium">{slot.time}</p>
                </div>
                <div>
                  {slot.medications.map((med, j) => (
                    <p key={j} className="text-sm text-slate">{med}</p>
                  ))}
                </div>
              </div>
              {slot.taken ? (
                <div className="flex items-center gap-2 text-forest">
                  <CheckCircle className="w-5 h-5" />
                  <span className="text-sm">Taken</span>
                </div>
              ) : (
                <Button
                  onClick={() => markAsTaken(slot.time)}
                  className="bg-forest hover:bg-forest/90 text-white"
                >
                  Mark as Taken
                </Button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Medication List */}
      <div className="bg-white border border-mist rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-medium text-slate">Your Medications</h3>
          <Button variant="ghost" size="sm" className="text-forest hover:bg-foam">
            <Bell className="w-4 h-4 mr-1.5" />
            Set Reminders
          </Button>
        </div>

        <div className="space-y-3">
          {medications.map((med) => (
            <div
              key={med.id}
              className="border border-mist rounded-lg overflow-hidden"
            >
              <button
                onClick={() => setExpandedMed(expandedMed === med.id ? null : med.id)}
                className="w-full flex items-center justify-between p-4 hover:bg-foam/50 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div
                    className="w-10 h-10 rounded-lg flex items-center justify-center"
                    style={{ backgroundColor: `${med.color}20` }}
                  >
                    <Pill className="w-5 h-5" style={{ color: med.color }} />
                  </div>
                  <div className="text-left">
                    <p className="font-medium text-slate">{med.name} {med.dosage}</p>
                    <p className="text-sm text-muted-foreground">{med.frequency} - {med.purpose}</p>
                  </div>
                </div>
                <ChevronDown className={cn(
                  "w-5 h-5 text-muted-foreground transition-transform",
                  expandedMed === med.id && "rotate-180"
                )} />
              </button>

              {expandedMed === med.id && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="border-t border-mist px-4 py-3 bg-foam/30"
                >
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <p className="text-muted-foreground mb-1">Schedule</p>
                      <p className="text-slate">{med.times.join(", ")}</p>
                    </div>
                    <div>
                      <p className="text-muted-foreground mb-1">Next Refill</p>
                      <p className="text-slate">{med.refillDate.toLocaleDateString()}</p>
                    </div>
                    <div className="col-span-2">
                      <p className="text-muted-foreground mb-1">Instructions</p>
                      <p className="text-slate">{med.instructions}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 mt-3 pt-3 border-t border-mist">
                    <Button variant="outline" size="sm" className="border-mist">
                      <Info className="w-4 h-4 mr-1.5" />
                      Drug Info
                    </Button>
                    <Button variant="outline" size="sm" className="border-mist">
                      <Calendar className="w-4 h-4 mr-1.5" />
                      Request Refill
                    </Button>
                  </div>
                </motion.div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
