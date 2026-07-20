"""Analytics endpoints for the dashboard."""

from __future__ import annotations

import csv
import io
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession, require_permission
from app.models.user import User
from app.services.analytics import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


def get_analytics_service(db: DbSession) -> AnalyticsService:
    return AnalyticsService(db)


Analytics = Annotated[AnalyticsService, Depends(get_analytics_service)]
CanView = Annotated[User, Depends(require_permission("analytics.view"))]
CanExport = Annotated[User, Depends(require_permission("analytics.export"))]


@router.get("/overview")
async def analytics_overview(user: CurrentUser, service: Analytics) -> dict[str, object]:
    """KPI counts and categorical distributions for the organization."""
    return await service.overview(user.organization_id)


@router.get("/dashboard")
async def analytics_dashboard(user: CanView, service: Analytics) -> dict[str, object]:
    """Full analytics dashboard: executive, equipment, maintenance, compliance,
    AI, knowledge graph, and rule-based insights."""
    return await service.dashboard(user.organization_id)


@router.get("/export")
async def export_analytics_csv(user: CanExport, service: Analytics) -> StreamingResponse:
    """Flatten the dashboard payload to CSV (section, metric, value)."""
    data = await service.dashboard(user.organization_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["section", "metric", "value"])
    for section, payload in data.items():
        if section in ("generated_at", "insights"):
            continue
        for metric, value in payload.items():  # type: ignore[union-attr]
            if isinstance(value, dict):
                for k, v in value.items():
                    writer.writerow([section, f"{metric}.{k}", v])
            elif isinstance(value, list):
                writer.writerow([section, metric, len(value)])
            else:
                writer.writerow([section, metric, value])
    for i, ins in enumerate(data["insights"], 1):  # type: ignore[arg-type]
        writer.writerow(["insights", f"{i}.{ins['severity']}.{ins['category']}", ins["text"]])
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="kira-analytics.csv"'},
    )
