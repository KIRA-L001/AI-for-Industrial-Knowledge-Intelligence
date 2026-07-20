"use client";

import { useEffect, useState } from "react";

import { EngineerDashboard } from "@/components/dashboard/engineer-dashboard";
import { LeadDashboard } from "@/components/dashboard/lead-dashboard";
import { SkeletonCard } from "@/components/dashboard/states";
import { dashboardRole, useAuthStore } from "@/lib/auth-store";

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  // Guard against hydration mismatch from the persisted auth store.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  if (!mounted) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <SkeletonCard key={i} rows={2} />
        ))}
      </div>
    );
  }

  return dashboardRole(user) === "lead" ? <LeadDashboard /> : <EngineerDashboard />;
}
