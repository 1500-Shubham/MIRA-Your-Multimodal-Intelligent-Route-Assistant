# Graph state - TripState joins this once trip planning lands.
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

    # set only on turns that produced a day-wise plan, so the PDF stage can pick it up later
    itinerary: str | None
