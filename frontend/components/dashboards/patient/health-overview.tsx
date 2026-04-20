"use client";

import { motion } from "framer-motion";
import {
  Heart,
  Activity,
  Pill,
  Calendar,
  TrendingUp,
  AlertCircle,
  CheckCircle,
  Clock,
  ArrowRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const healthMetrics = [
  { label: "Blood Pressure", value: "120/80", unit: "mmHg", status: "normal", icon: Activity, trend: "stable" },
  { label: "Heart Rate", value: "72", unit: "bpm", status: "normal", icon: Heart, trend: "stable" },
  { label: "Blood Sugar", value: "95", unit: "mg/dL", status: "normal", icon: TrendingUp, trend: "improving" },
  { label: "Weight", value: "175", unit: "lbs", status: "attention", icon: Activity, trend: "increasing" },
];

const upcomingMedications = [
  { name: "Metformin 500mg", time: "8:00 AM", taken: true },
  { name: "Lisinopril 10mg", time: "8:00 AM", taken: true },
  { name: "Metformin 500mg", time: "6:00 PM", taken: false },
  { name: "Atorvastatin 20mg", time: "9:00 PM", taken: false },
];

const upcomingAppointments = [
  { doctor: "Dr. Sarah Chen", specialty: "Cardiologist", date: "March 20, 2024", time: "10:00 AM" },
  { doctor: "Dr. Michael Park", specialty: "Endocrinologist", date: "April 5, 2024", time: "2:30 PM" },
];

const recentQuestions = [
  { question: "What are the side effects of metformin?", date: "2 days ago", status: "answered" },
  { question: "Can I take ibuprofen with my blood pressure medication?", date: "1 week ago", status: "answered" },
];

export function HealthOverview() {
  return (
    <div className="max-w-6xl mx-auto">
      {/* Welcome Section */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-forest mb-2">Good morning, John</h1>
        <p className="text-muted-foreground">Here&apos;s your health summary for today</p>
      </div>

      {/* Health Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {healthMetrics.map((metric, index) => (
          <motion.div
            key={metric.label}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.1 }}
            className={cn(
              "bg-white border rounded-xl p-5",
              metric.status === "normal" ? "border-mist" : "border-amber-caution"
            )}
          >
            <div className="flex items-center justify-between mb-3">
              <div className={cn(
                "w-10 h-10 rounded-lg flex items-center justify-center",
                metric.status === "normal" ? "bg-foam" : "bg-amber-50"
              )}>
                <metric.icon className={cn(
                  "w-5 h-5",
                  metric.status === "normal" ? "text-forest" : "text-amber-caution"
                )} />
              </div>
              {metric.status === "attention" && (
                <AlertCircle className="w-5 h-5 text-amber-caution" />
              )}
            </div>
            <p className="text-2xl font-semibold text-slate mb-0.5">
              {metric.value}
              <span className="text-sm font-normal text-muted-foreground ml-1">{metric.unit}</span>
            </p>
            <p className="text-sm text-muted-foreground">{metric.label}</p>
          </motion.div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Today's Medications */}
        <div className="bg-white border border-mist rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Pill className="w-5 h-5 text-forest" />
              <h3 className="font-medium text-slate">Today&apos;s Medications</h3>
            </div>
            <span className="text-sm text-muted-foreground">
              {upcomingMedications.filter((m) => m.taken).length}/{upcomingMedications.length} taken
            </span>
          </div>
          
          <div className="space-y-3">
            {upcomingMedications.map((med, i) => (
              <div
                key={i}
                className={cn(
                  "flex items-center justify-between p-3 rounded-lg",
                  med.taken ? "bg-foam" : "bg-amber-50"
                )}
              >
                <div className="flex items-center gap-3">
                  {med.taken ? (
                    <CheckCircle className="w-5 h-5 text-forest" />
                  ) : (
                    <Clock className="w-5 h-5 text-amber-caution" />
                  )}
                  <div>
                    <p className={cn("text-sm font-medium", med.taken ? "text-slate" : "text-slate")}>
                      {med.name}
                    </p>
                    <p className="text-xs text-muted-foreground">{med.time}</p>
                  </div>
                </div>
                {!med.taken && (
                  <Button size="sm" className="bg-forest hover:bg-forest/90 text-white h-8">
                    Mark Taken
                  </Button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Upcoming Appointments */}
        <div className="bg-white border border-mist rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Calendar className="w-5 h-5 text-forest" />
              <h3 className="font-medium text-slate">Upcoming Appointments</h3>
            </div>
            <Button variant="ghost" size="sm" className="text-forest hover:bg-foam">
              View All
            </Button>
          </div>

          <div className="space-y-4">
            {upcomingAppointments.map((apt, i) => (
              <div key={i} className="flex items-center gap-4 p-3 bg-foam rounded-lg">
                <div className="w-12 h-12 rounded-lg bg-mint flex items-center justify-center text-forest font-medium">
                  {apt.date.split(" ")[1].replace(",", "")}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate">{apt.doctor}</p>
                  <p className="text-xs text-muted-foreground">{apt.specialty}</p>
                  <p className="text-xs text-forest mt-1">{apt.date} at {apt.time}</p>
                </div>
                <Button variant="outline" size="sm" className="border-mist text-forest hover:bg-white">
                  Reschedule
                </Button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Recent Questions */}
      <div className="mt-6 bg-white border border-mist rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-medium text-slate">Recent Health Questions</h3>
          <Button variant="ghost" size="sm" className="text-forest hover:bg-foam">
            Ask New Question
            <ArrowRight className="w-4 h-4 ml-1" />
          </Button>
        </div>

        <div className="space-y-3">
          {recentQuestions.map((q, i) => (
            <div key={i} className="flex items-center justify-between p-3 bg-foam rounded-lg">
              <div>
                <p className="text-sm text-slate">{q.question}</p>
                <p className="text-xs text-muted-foreground mt-1">{q.date}</p>
              </div>
              <span className="px-2 py-1 text-xs bg-mint text-forest rounded-full">
                {q.status}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Health Tips */}
      <div className="mt-6 bg-gradient-to-r from-forest to-sage rounded-xl p-6 text-white">
        <h3 className="font-medium mb-2">Daily Health Tip</h3>
        <p className="text-white/90 text-sm leading-relaxed">
          Taking your blood pressure medication at the same time each day helps maintain consistent levels 
          and maximizes effectiveness. Set a daily reminder to stay on track with your health goals.
        </p>
      </div>
    </div>
  );
}
