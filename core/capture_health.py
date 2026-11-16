"""Interpret current and historical capture issues without altering saved evidence."""


def capture_issues(errors: list[str], warnings: list[str]) -> tuple[list[str], list[str]]:
    """Separate legacy input-overflow notices from known processing failures."""
    failures, notices = [], list(warnings)
    for error in errors:
        if error == "Audio device reported input overflow; transcript may have gaps.":
            notices.append("The microphone reported input overflow. Some audio samples were dropped; "
                           "whether speech was lost is unknown. Review the transcript. "
                           "Timestamps after a dropout may be approximate.")
        else:
            failures.append(error)
    return failures, list(dict.fromkeys(notices))
