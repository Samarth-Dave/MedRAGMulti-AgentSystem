"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BarChart3,
  TrendingUp,
  Clock,
  Search,
  FileText,
  Target,
  Calendar,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const stats = [
  { label: "Total Searches", value: "1,247", change: "+12%", up: true, icon: Search },
  { label: "Papers Read", value: "342", change: "+8%", up: true, icon: FileText },
  { label: "Avg. Session Time", value: "24m", change: "-3%", up: false, icon: Clock },
  { label: "Collections Created", value: "18", change: "+2", up: true, icon: Target },
];

const topSearches = [
  { term: "SGLT2 inhibitors cardiovascular outcomes", count: 47 },
  { term: "Type 2 diabetes management guidelines", count: 38 },
  { term: "Heart failure with preserved ejection fraction", count: 31 },
  { term: "Immunotherapy checkpoint inhibitors", count: 28 },
  { term: "Atrial fibrillation anticoagulation", count: 24 },
];

const recentActivity = [
  { type: "search", content: "Searched: GLP-1 receptor agonists weight loss", time: "2 hours ago" },
  { type: "save", content: "Saved paper to Diabetes Research 2024", time: "3 hours ago" },
  { type: "export", content: "Exported 12 citations in Vancouver format", time: "5 hours ago" },
  { type: "collection", content: "Created collection: Heart Failure Studies", time: "1 day ago" },
  { type: "search", content: "Searched: ARNI vs ACE inhibitors", time: "1 day ago" },
];

const weeklyData = [
  { day: "Mon", searches: 45, papers: 12 },
  { day: "Tue", searches: 62, papers: 18 },
  { day: "Wed", searches: 38, papers: 8 },
  { day: "Thu", searches: 71, papers: 22 },
  { day: "Fri", searches: 55, papers: 15 },
  { day: "Sat", searches: 23, papers: 6 },
  { day: "Sun", searches: 18, papers: 4 },
];

export function ResearchAnalytics() {
  const [timeRange, setTimeRange] = useState<"week" | "month" | "year">("week");
  const maxSearches = Math.max(...weeklyData.map((d) => d.searches));

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-foam mb-2">Research Analytics</h1>
          <p className="text-mist">Track your research activity and patterns</p>
        </div>
        <div className="flex items-center gap-1 bg-[#142A1D] border border-[#2E4A3A] rounded-lg p-1">
          {(["week", "month", "year"] as const).map((range) => (
            <button
              key={range}
              onClick={() => setTimeRange(range)}
              className={cn(
                "px-3 py-1.5 text-sm rounded capitalize transition-colors",
                timeRange === range
                  ? "bg-sage text-[#0D1F15]"
                  : "text-mist hover:text-foam"
              )}
            >
              {range}
            </button>
          ))}
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {stats.map((stat, index) => (
          <motion.div
            key={stat.label}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.1 }}
            className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-5"
          >
            <div className="flex items-center justify-between mb-3">
              <div className="w-10 h-10 rounded-lg bg-sage/20 flex items-center justify-center">
                <stat.icon className="w-5 h-5 text-sage" />
              </div>
              <span
                className={cn(
                  "flex items-center text-sm font-medium",
                  stat.up ? "text-confidence-hi" : "text-crimson-alert"
                )}
              >
                {stat.up ? (
                  <ArrowUpRight className="w-4 h-4 mr-0.5" />
                ) : (
                  <ArrowDownRight className="w-4 h-4 mr-0.5" />
                )}
                {stat.change}
              </span>
            </div>
            <p className="text-3xl font-semibold text-foam mb-1">{stat.value}</p>
            <p className="text-sm text-mist">{stat.label}</p>
          </motion.div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Activity Chart */}
        <div className="lg:col-span-2 bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-foam font-medium">Weekly Activity</h3>
            <div className="flex items-center gap-4 text-sm">
              <span className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-sage" />
                Searches
              </span>
              <span className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-info-blue" />
                Papers Read
              </span>
            </div>
          </div>

          <div className="flex items-end justify-between gap-2 h-48">
            {weeklyData.map((day, i) => (
              <div key={day.day} className="flex-1 flex flex-col items-center gap-2">
                <div className="w-full flex flex-col items-center gap-1 flex-1 justify-end">
                  <motion.div
                    initial={{ height: 0 }}
                    animate={{ height: `${(day.searches / maxSearches) * 100}%` }}
                    transition={{ delay: i * 0.1, duration: 0.5 }}
                    className="w-full max-w-[24px] bg-sage rounded-t"
                  />
                </div>
                <span className="text-xs text-mist">{day.day}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Top Searches */}
        <div className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-6">
          <h3 className="text-foam font-medium mb-4">Top Searches</h3>
          <div className="space-y-3">
            {topSearches.map((search, i) => (
              <div key={i} className="flex items-center gap-3">
                <span className="text-sm text-mist w-5">{i + 1}.</span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-foam truncate">{search.term}</p>
                  <div className="mt-1 h-1.5 bg-[#1D3326] rounded-full overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${(search.count / topSearches[0].count) * 100}%` }}
                      transition={{ delay: i * 0.1, duration: 0.5 }}
                      className="h-full bg-sage rounded-full"
                    />
                  </div>
                </div>
                <span className="text-sm text-mist">{search.count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="mt-6 bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-6">
        <h3 className="text-foam font-medium mb-4">Recent Activity</h3>
        <div className="space-y-4">
          {recentActivity.map((activity, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.05 }}
              className="flex items-center gap-4 pb-4 border-b border-[#2E4A3A] last:border-0 last:pb-0"
            >
              <div
                className={cn(
                  "w-8 h-8 rounded-lg flex items-center justify-center",
                  activity.type === "search" && "bg-info-blue/20",
                  activity.type === "save" && "bg-sage/20",
                  activity.type === "export" && "bg-amber-caution/20",
                  activity.type === "collection" && "bg-confidence-hi/20"
                )}
              >
                {activity.type === "search" && <Search className="w-4 h-4 text-info-blue" />}
                {activity.type === "save" && <FileText className="w-4 h-4 text-sage" />}
                {activity.type === "export" && <BarChart3 className="w-4 h-4 text-amber-caution" />}
                {activity.type === "collection" && <Target className="w-4 h-4 text-confidence-hi" />}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm text-foam truncate">{activity.content}</p>
              </div>
              <span className="text-xs text-mist whitespace-nowrap">{activity.time}</span>
            </motion.div>
          ))}
        </div>
      </div>
    </div>
  );
}
