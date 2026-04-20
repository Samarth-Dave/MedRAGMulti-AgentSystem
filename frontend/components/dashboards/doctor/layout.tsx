"use client";

import { ReactNode } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Search,
  FolderOpen,
  BookMarked,
  BarChart3,
  GitCompare,
  StickyNote,
  Stethoscope,
  Bell,
  Settings,
  LogOut,
  ChevronRight,
  Home,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type DoctorTab = "search" | "collections" | "citations" | "analytics" | "compare" | "notes";

interface DoctorDashboardLayoutProps {
  children: ReactNode;
  activeTab: DoctorTab;
  onTabChange: (tab: DoctorTab) => void;
}

const navItems = [
  { id: "search", label: "Research Search", icon: Search, description: "Advanced literature search" },
  { id: "collections", label: "Saved Collections", icon: FolderOpen, description: "Organize your research" },
  { id: "citations", label: "Citation Manager", icon: BookMarked, description: "Manage references" },
  { id: "analytics", label: "Research Analytics", icon: BarChart3, description: "Track your activity" },
  { id: "compare", label: "Evidence Comparison", icon: GitCompare, description: "Compare studies" },
  { id: "notes", label: "Research Notes", icon: StickyNote, description: "Clinical annotations" },
] as const;

export function DoctorDashboardLayout({ children, activeTab, onTabChange }: DoctorDashboardLayoutProps) {
  return (
    <div className="min-h-screen bg-[#0D1F15] text-foam">
      {/* Top Navigation */}
      <header className="sticky top-0 z-50 border-b border-[#2E4A3A] bg-[#0D1F15]/95 backdrop-blur-sm">
        <div className="flex items-center justify-between px-6 py-3">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 group">
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-sage/20 group-hover:bg-sage/30 transition-colors">
                <Stethoscope className="w-5 h-5 text-sage" />
              </div>
              <div>
                <span className="font-serif text-lg text-foam">MedQA</span>
                <span className="text-xs text-sage ml-1.5 px-1.5 py-0.5 rounded bg-sage/20">Research</span>
              </div>
            </Link>
            
            <nav className="hidden md:flex items-center gap-1">
              <Link href="/">
                <Button variant="ghost" size="sm" className="text-mist hover:text-foam hover:bg-[#1D3326]">
                  <Home className="w-4 h-4 mr-1.5" />
                  Home
                </Button>
              </Link>
              <ChevronRight className="w-4 h-4 text-mist/50" />
              <span className="text-sm text-foam">Doctor Dashboard</span>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <Button variant="ghost" size="icon" className="text-mist hover:text-foam hover:bg-[#1D3326] relative">
              <Bell className="w-5 h-5" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-sage" />
            </Button>
            <Button variant="ghost" size="icon" className="text-mist hover:text-foam hover:bg-[#1D3326]">
              <Settings className="w-5 h-5" />
            </Button>
            <div className="w-px h-6 bg-[#2E4A3A] mx-1" />
            <div className="flex items-center gap-3">
              <div className="text-right hidden sm:block">
                <p className="text-sm font-medium text-foam">Dr. Sarah Chen</p>
                <p className="text-xs text-mist">Cardiologist</p>
              </div>
              <div className="w-9 h-9 rounded-full bg-gradient-to-br from-sage to-forest flex items-center justify-center text-white font-medium text-sm">
                SC
              </div>
            </div>
          </div>
        </div>
      </header>

      <div className="flex">
        {/* Sidebar Navigation */}
        <aside className="sticky top-[57px] h-[calc(100vh-57px)] w-64 border-r border-[#2E4A3A] bg-[#0D1F15] overflow-y-auto hidden lg:block">
          <div className="p-4">
            <p className="text-xs font-medium text-mist uppercase tracking-wider mb-3 px-3">Research Tools</p>
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => onTabChange(item.id as DoctorTab)}
                    className={cn(
                      "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all group",
                      isActive
                        ? "bg-sage/20 text-foam"
                        : "text-mist hover:text-foam hover:bg-[#1D3326]"
                    )}
                  >
                    <Icon className={cn("w-5 h-5", isActive ? "text-sage" : "text-mist group-hover:text-sage")} />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{item.label}</p>
                      <p className="text-xs text-mist truncate">{item.description}</p>
                    </div>
                    {isActive && (
                      <motion.div
                        layoutId="doctor-nav-indicator"
                        className="w-1 h-8 rounded-full bg-sage"
                        transition={{ type: "spring", bounce: 0.2, duration: 0.4 }}
                      />
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-[#2E4A3A]">
            <Link href="/patient">
              <Button variant="outline" size="sm" className="w-full border-[#2E4A3A] text-mist hover:text-foam hover:bg-[#1D3326]">
                Switch to Patient View
              </Button>
            </Link>
          </div>
        </aside>

        {/* Mobile Navigation */}
        <div className="lg:hidden sticky top-[57px] z-40 w-full bg-[#0D1F15] border-b border-[#2E4A3A] overflow-x-auto">
          <div className="flex items-center gap-1 p-2 min-w-max">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onTabChange(item.id as DoctorTab)}
                  className={cn(
                    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm whitespace-nowrap transition-all",
                    isActive
                      ? "bg-sage/20 text-foam"
                      : "text-mist hover:text-foam hover:bg-[#1D3326]"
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
