import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

UNAVAILABLE = "Ask Nitin is temporarily unavailable. You can still browse the project case studies."
RETRY = "The assistant couldn’t finish this reply. Please try again."
BUSY = "Ask Nitin is busy. Please try again in a few seconds."
QUOTA = "Ask Nitin has reached its current message budget. Please try again later."
OUT_OF_SCOPE = "I only answer questions about Nitin Daswani and his public work."
UNKNOWN = "I don’t have verified public information about that part of Nitin’s background."


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "model"]
    parts: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1800)]] = Field(min_length=1, max_length=1)

    @model_validator(mode="after")
    def limit_user_message(self):
        if self.role == "user" and len(self.parts[0]) > 600:
            raise ValueError("Each question must be at most 600 characters.")
        return self


class Conversation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[Message] = Field(min_length=1, max_length=7)

    @model_validator(mode="after")
    def validate_turns(self):
        expected = ["user", "model"] * 4
        if len(self.messages) % 2 == 0 or any(
            message.role != role for message, role in zip(self.messages, expected)
        ):
            raise ValueError("A conversation must alternate roles and end with a question.")
        return self


class AssistantRequest(Conversation):
    context: str = Field(min_length=1, max_length=3200)


def event(payload):
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
