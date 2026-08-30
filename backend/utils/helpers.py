# Small pure helpers with no project dependencies.


# with tools bound Gemini returns a list of content blocks rather than a plain string
def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") for part in content if isinstance(part, dict))


# walks back to the last human message to see what this turn actually did
def turn_used_tools(messages) -> bool:
    for message in reversed(messages):
        if message.type == "human":
            return False
        if message.type == "tool":
            return True
    return False


def _money(value: int | None) -> str:
    return f"Rs {value:,}" if value is not None else "not costed"


# the structured plan is the source of truth; this is only a view of it
def render_itinerary(plan) -> str:
    lines = [plan.title, f"{plan.travellers} traveller(s)", ""]

    for day in plan.days:
        header = f"Day {day.day}" + (f" - {day.date}" if day.date else "")
        lines += [header, f"  {day.summary}"]

        for leg in day.legs:
            bits = [f"{leg.mode}: {leg.origin} to {leg.destination}"]
            if leg.depart and leg.arrive:
                bits.append(f"{leg.depart} - {leg.arrive}")
            if leg.duration_hours is not None:
                bits.append(f"{leg.duration_hours}h")
            if leg.distance_km is not None:
                bits.append(f"{leg.distance_km} km")
            if leg.operator:
                bits.append(leg.operator + (f" {leg.reference}" if leg.reference else ""))
            bits.append(_money(leg.cost_inr))
            lines.append("  " + " | ".join(bits))

        if day.stay:
            price = f"Rs {day.stay.price_inr_per_night:,}/night" if day.stay.price_inr_per_night else "price not available"
            lines.append(f"  stay: {day.stay.name} ({day.stay.kind or 'stay'}) - {price}")
        for activity in day.activities:
            lines.append(f"  - {activity}")
        if day.weather:
            lines.append(f"  weather: {day.weather}")
        if day.travel_hours:
            lines.append(f"  travel today: {day.travel_hours}h")
        lines.append("")

    lines += [
        "Totals",
        f"  travel hours: {plan.total_travel_hours}",
        f"  transport: {_money(plan.total_transport_cost_inr)}",
    ]
    lines += [f"  note: {n}" for n in plan.notes]
    return "\n".join(lines)


# threads created before the itinerary became structured hold prose, so anything else is dropped
def as_itinerary(value) -> dict | None:
    return value if isinstance(value, dict) else None


# totals are arithmetic, so they are computed here rather than trusted from the model
def normalise_itinerary(plan):
    for day in plan.days:
        day.travel_hours = round(sum(leg.duration_hours or 0 for leg in day.legs), 2)

    plan.total_travel_hours = round(sum(day.travel_hours for day in plan.days), 2)

    costs = [leg.cost_inr for day in plan.days for leg in day.legs if leg.cost_inr is not None]
    plan.total_transport_cost_inr = sum(costs) if costs else None

    for index, day in enumerate(plan.days, start=1):
        day.day = index
    return plan
