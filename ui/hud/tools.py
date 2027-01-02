_last_potion_message = None


def consume_last_potion_message():
    """Returns and clears the latest potion consumption status message, if any."""
    global _last_potion_message
    msg = _last_potion_message
    _last_potion_message = None
    return msg
