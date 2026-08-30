# Graph state and the typed payloads that cross its boundaries.
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class TravelLeg(BaseModel):
    mode: Literal["flight", "train", "bus", "car", "ferry", "walk", "other"]
    origin: str
    destination: str
    depart: str | None = Field(default=None, description="Local departure time, if a tool returned one")
    arrive: str | None = Field(default=None, description="Local arrival time, if a tool returned one")
    duration_hours: float | None = None
    distance_km: float | None = None
    cost_inr: int | None = Field(default=None, description="Total for all travellers, only if a tool returned it")
    operator: str | None = Field(default=None, description="Airline, railway or bus operator")
    reference: str | None = Field(default=None, description="Flight or train number")
    booking_url: str | None = None


class Stay(BaseModel):
    name: str
    kind: str | None = Field(default=None, description="hotel, guest_house, hostel or resort")
    area: str | None = None
    price_inr_per_night: int | None = Field(default=None, description="Only if a tool returned a price. Usually null.")
    note: str | None = None


class DayPlan(BaseModel):
    day: int
    date: str | None = Field(default=None, description="ISO date when the trip dates are known")
    summary: str = Field(description="One line on what this day is")
    legs: list[TravelLeg] = Field(default_factory=list)
    stay: Stay | None = Field(default=None, description="Where the night is spent, null on the final day")
    activities: list[str] = Field(default_factory=list)
    weather: str | None = Field(default=None, description="Include whether it is a forecast or a historical average")
    travel_hours: float = Field(default=0, description="Total hours travelling on this day")


class Itinerary(BaseModel):
    title: str
    travellers: int = 1
    days: list[DayPlan]
    total_travel_hours: float = 0
    total_transport_cost_inr: int | None = None
    notes: list[str] = Field(default_factory=list, description="What is not costed or not checked")


# what the graph hands back when it pauses at the approval gate
class ApprovalRequest(BaseModel):
    question: str = Field(description="What the traveller is being asked")
    itinerary: Itinerary | None = Field(default=None, description="The plan awaiting a verdict")
    revisions_used: int = Field(description="Reworks already spent on this thread")
    revisions_left: int = Field(description="Reworks still allowed before the plan is final")


# what the export node writes when it produces a file
class Artifact(BaseModel):
    file: str
    path: str
    bytes: int


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

    # the structured plan is the source of truth; prose and PDF are both rendered from it
    itinerary: dict | None

    # how many times the traveller has sent the plan back for rework
    revisions: int

    # what the traveller said at the approval gate - accept, revise, export or limit
    decision: str | None

    # where the last exported file landed
    artifact: dict | None
