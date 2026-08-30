# Local tools the model calls directly. PDF today, more formats later.
import re
from datetime import datetime, timezone
from typing import Annotated

from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from agents.graph.state import Itinerary
from config.settings import settings
from utils.helpers import booking_links

ARTIFACTS = settings.mira_checkpoint_db.parent / "artifacts"


def _styles() -> dict:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontSize=22, spaceAfter=2 * mm),
        "sub": ParagraphStyle("s", parent=base["BodyText"], fontSize=10, textColor=colors.grey),
        "day": ParagraphStyle("d", parent=base["Heading2"], fontSize=13, spaceBefore=6 * mm, spaceAfter=1 * mm),
        "body": ParagraphStyle("b", parent=base["BodyText"], fontSize=10, leading=14),
        "cell": ParagraphStyle("c", parent=base["BodyText"], fontSize=9, leading=12),
    }


def _money(value: int | None) -> str:
    return f"Rs {value:,}" if value is not None else "not costed"


def _leg_rows(day, styles) -> Table | None:
    if not day.legs:
        return None
    rows = [["Mode", "Route", "Times", "Duration", "Cost"]]
    for leg in day.legs:
        times = f"{leg.depart} - {leg.arrive}" if leg.depart and leg.arrive else "-"
        duration = f"{leg.duration_hours}h" if leg.duration_hours is not None else "-"
        if leg.distance_km is not None:
            duration += f" / {leg.distance_km} km"
        route = f"{leg.origin} to {leg.destination}"
        if leg.operator:
            route += f"<br/>{leg.operator}" + (f" {leg.reference}" if leg.reference else "")
        if leg.booking_url:
            route += f'<br/><link href="{leg.booking_url}" color="#3b4ea8">book this flight</link>'
        rows.append([leg.mode, Paragraph(route, styles["cell"]), times, duration, _money(leg.cost_inr)])

    table = Table(rows, colWidths=[18 * mm, 62 * mm, 32 * mm, 34 * mm, 28 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeaff")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def render_pdf(plan: Itinerary, thread_id: str) -> dict:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", thread_id)[:60]
    path = ARTIFACTS / f"{safe}-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.pdf"

    styles = _styles()
    story = [
        Paragraph(plan.title, styles["title"]),
        Paragraph(f"{plan.travellers} traveller(s) &middot; {len(plan.days)} days &middot; "
                  f"generated {datetime.now(timezone.utc):%d %B %Y}", styles["sub"]),
        Spacer(1, 4 * mm),
    ]

    for day in plan.days:
        block = [Paragraph(f"Day {day.day}" + (f" &middot; {day.date}" if day.date else ""), styles["day"]),
                 Paragraph(day.summary, styles["body"])]
        table = _leg_rows(day, styles)
        if table is not None:
            block += [Spacer(1, 2 * mm), table]
        if day.stay:
            price = f"Rs {day.stay.price_inr_per_night:,} per night" if day.stay.price_inr_per_night else "price not available"
            block.append(Paragraph(f"<b>Stay</b> {day.stay.name} ({day.stay.kind or 'stay'}) &middot; {price}", styles["body"]))
        for activity in day.activities:
            block.append(Paragraph(f"&bull; {activity}", styles["body"]))
        if day.weather:
            block.append(Paragraph(f"<b>Weather</b> {day.weather}", styles["body"]))
        if day.travel_hours:
            block.append(Paragraph(f"<b>Travel today</b> {day.travel_hours} hours", styles["body"]))
        story.append(KeepTogether(block))

    story += [Spacer(1, 6 * mm), Paragraph("Totals", styles["day"]),
              Paragraph(f"Travel hours: {plan.total_travel_hours}", styles["body"]),
              Paragraph(f"Transport: {_money(plan.total_transport_cost_inr)}", styles["body"])]
    for note in plan.notes:
        story.append(Paragraph(f"&bull; {note}", styles["body"]))

    links = booking_links(plan)
    if links:
        story += [Spacer(1, 6 * mm), Paragraph("Book these yourself", styles["day"]),
                  Paragraph("MIRA does not book. These open the operator's own page.", styles["sub"]),
                  Spacer(1, 2 * mm)]
        for label, url in links:
            story.append(Paragraph(f'{label}<br/><link href="{url}" color="#3b4ea8">{url}</link>', styles["body"]))
            story.append(Spacer(1, 2 * mm))

    SimpleDocTemplate(str(path), pagesize=A4, title=plan.title,
                      leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=18 * mm, bottomMargin=18 * mm).build(story)

    return {"file": path.name, "path": str(path), "bytes": path.stat().st_size}


# state, config and the call id are injected by LangGraph, so the model calls this with no arguments
@tool
def export_itinerary_pdf(
    state: Annotated[dict, InjectedState],
    config: RunnableConfig,
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> Command:
    """Export the itinerary already agreed in this conversation to a PDF the traveller can keep.

    Call this only when the traveller asks for a PDF, a file, a download or something to print.
    There must already be an itinerary in this conversation - it exports that one and cannot
    invent a plan. Returns the filename, which the traveller downloads from /artifacts/{filename}.
    """
    stored = state.get("itinerary")
    if not isinstance(stored, dict) or not stored.get("days"):
        return Command(update={"messages": [ToolMessage(
            "There is no itinerary to export yet. Build the plan first, then ask again.",
            tool_call_id=tool_call_id)]})

    thread_id = config.get("configurable", {}).get("thread_id", "mira")
    artifact = render_pdf(Itinerary.model_validate(stored), thread_id)

    # returning a Command lets the tool write artifact into state, not just reply with text
    return Command(update={
        "artifact": artifact,
        "messages": [ToolMessage(
            f"Exported to {artifact['file']} ({artifact['bytes']} bytes). "
            f"Download it from /artifacts/{artifact['file']}",
            tool_call_id=tool_call_id)],
    })
