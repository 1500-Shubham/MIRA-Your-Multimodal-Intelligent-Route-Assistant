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
