"""Classify Ollama's known repeat-abort without masking unrelated failures."""
class RepeatLimitError(RuntimeError):
    pass

def is_repeat_limit(message):
    return "token repeat limit reached" in str(message).casefold()

def raise_ollama_error(message):
    if is_repeat_limit(message):
        raise RepeatLimitError("Ollama stopped a repetitive generation.")
    raise ValueError("Ollama: "+str(message))
