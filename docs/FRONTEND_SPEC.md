# Frontend Spec

Next.js 15 (App Router) · TypeScript · Tailwind + design tokens · TanStack Query · Zustand (persisted auth) · react-force-graph-3d · react-markdown + KaTeX.

## Layout

```
apps/web/
├── app/
│   ├── (app)/            # authed pages: dashboard, equipment, maintenance,
│   │                     # documents, graph, compliance, analytics, projects
│   │                     # (Team), copilot, settings, reports, rca
│   ├── login/ register/  # auth pages (engineer join → pending approval screen)
│   └── page.tsx          # marketing landing
├── components/
│   ├── ui/               # Card, Button, Input, Modal, Table (shadcn-style)
│   ├── dashboard/        # KpiCard, Panel, Sparkline, charts, primitives
│   ├── maintenance/      # WorkOrderBoard (kanban + assign/complete popups)
│   ├── compliance/       # ViolationBoard (4 lanes, scrollable)
│   └── graph/            # 3D GraphCanvas + NodeDrawer
├── lib/hooks/            # one use-<domain>.ts per API area (TanStack Query)
└── public/sim-control.html  # standalone simulation control page (not in nav)
```

## Conventions

- **Data**: every API area has a hook file (`use-maintenance.ts`, …) wrapping `apiFetch` with the auth token; mutations invalidate their query keys
- **Design tokens**: HSL CSS variables in `globals.css` (light + dark), exposed via Tailwind (`primary`, `success`, `warning`, shadow scale, `font-mono` for metrics)
- **Role-aware UI**: sidebar + actions filter by `dashboardRole(user)` and backend permissions (`usePermissions`); backend always re-enforces
- **Streaming**: copilot consumes SSE (`streamSSE`) — steps → answer tokens → metadata; renders markdown + LaTeX
- **Auth persistence**: Zustand store hydrates from localStorage after first render (redirect waits for hydration)

## Notable pages

- **Graph**: 3D force graph, search/freeze/focus/rebuild, right-click expands neighborhoods
- **Maintenance**: kanban lanes (Backlog/Scheduled/Active/Done) driven by the WO state machine
- **Compliance**: lanes mirror maintenance progress; violations auto-close on repair
- **Documents**: click filename to download (streamed); private/public badge; engineers delete own only
