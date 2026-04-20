"use client";

import { ReactNode } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  LayoutDashboard,
  Stethoscope,
  Pill,
  BookOpen,
  History,
  Share2,
  Heart,
  Bell,
  Settings,
  ChevronRight,
  Home,
  User,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type PatientTab = "overview" | "symptoms" | "medications" | "education" | "history" | "share";

interface PatientDashboardLayoutProps {
  children: ReactNode;
  activeTab: PatientTab;
  onTabChange: (tab: PatientTab) => void;
}

const navItems = [
  { id: "overview", label: "Health Overview", icon: LayoutDashboard, description: "Your health at a glance" },
  { id: "symptoms", label: "Symptom Checker", icon: Stethoscope, description: "Check your symptoms" },
  { id: "medications", label: "Medications", icon: Pill, description: "Track your medications" },
  { id: "education", label: "Health Education", icon: BookOpen, description: "Learn about your condition" },
  { id: "history", label: "Question History", icon: History, description: "Past medical questions" },
  { id: "share", label: "Share with Doctor", icon: Share2, description: "Export for appointments" },
] as const;

export function PatientDashboardLayout({ children, activeTab, onTabChange }: PatientDashboardLayoutProps) {
  return (
    <div className="min-h-screen bg-foam">
      {/* Top Navigation */}
      <header className="sticky top-0 z-50 border-b border-mist bg-white/95 backdrop-blur-sm">
        <div className="flex items-center justify-between px-6 py-3">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 group">
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-foam group-hover:bg-mint transition-colors">
                <Heart className="w-5 h-5 text-forest" />
              </div>
              <div>
                <span className="font-serif text-lg text-forest">MedQA</span>
                <span className="text-xs text-forest ml-1.5 px-1.5 py-0.5 rounded bg-mint">Patient</span>
              </div>
            </Link>
            
            <nav className="hidden md:flex items-center gap-1">
              <Link href="/">
                <Button variant="ghost" size="sm" className="text-slate hover:text-forest hover:bg-foam">
                  <Home className="w-4 h-4 mr-1.5" />
                  Home
                </Button>
              </Link>
              <ChevronRight className="w-4 h-4 text-mist" />
              <span className="text-sm text-forest">Patient Dashboard</span>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <Button variant="ghost" size="icon" className="text-slate hover:text-forest hover:bg-foam relative">
              <Bell className="w-5 h-5" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-forest" />
            </Button>
            <Button variant="ghost" size="icon" className="text-slate hover:text-forest hover:bg-foam">
              <Settings className="w-5 h-5" />
            </Button>
            <div className="w-px h-6 bg-mist mx-1" />
            <div className="flex items-center gap-3">
              <div className="text-right hidden sm:block">
                <p className="text-sm font-medium text-slate">John Smith</p>
                <p className="text-xs text-muted-foreground">Patient ID: 12345</p>
              </div>
              <div className="w-9 h-9 rounded-full bg-gradient-to-br from-mint to-sage flex items-center justify-center text-forest font-medium text-sm">
                JS
              </div>
            </div>
          </div>
        </div>
      </header>

      <div className="flex">
        {/* Sidebar Navigation */}
        <aside className="sticky top-[57px] h-[calc(100vh-57px)] w-64 border-r border-mist bg-white overflow-y-auto hidden lg:block">
          <div className="p-4">
            <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-3 px-3">Your Health Tools</p>
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => onTabChange(item.id as PatientTab)}
                    className={cn(
                      "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all group",
                      isActive
                        ? "bg-foam text-forest"
                        : "text-slate hover:text-forest hover:bg-foam/50"
                    )}
                  >
                    <Icon className={cn("w-5 h-5", isActive ? "text-forest" : "text-muted-foreground group-hover:text-forest")} />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{item.label}</p>
                      <p className="text-xs text-muted-foreground truncate">{item.description}</p>
                    </div>
                    {isActive && (
                      <motion.div
                        layoutId="patient-nav-indicator"
                        className="w-1 h-8 rounded-full bg-forest"
                        transition={{ type: "spring", bounce: 0.2, duration: 0.4 }}
                      />
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-mist bg-white">
            <Link href="/doctor">
              <Button variant="outline" size="sm" className="w-full border-mist text-slate hover:text-forest hover:bg-foam">
                Switch to Doctor View
              </Button>
            </Link>
          </div>
        </aside>

        {/* Mobile Navigation */}
        <div className="lg:hidden sticky top-[57px] z-40 w-full bg-white border-b border-mist overflow-x-auto">
          <div className="flex items-center gap-1 p-2 min-w-max">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onTabChange(item.id as PatientTab)}
                  className={cn(
                    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm whitespace-nowrap transition-all",
                    isActive
                      ? "bg-foam text-forest"
                      : "text-slate hover:text-forest hover:bg-foam/50"
                  )}
                >
                  <Icon className="w-4 h-4" />
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Main Content */}
        <main className="flex-1 min-h-[calc(100vh-57px)] p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
