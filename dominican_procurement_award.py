"""Read an active award from a single-process DGCP package."""

from procurement_award import DGCP_SOURCE as SOURCE, LABEL, award_event as published_award_event


def award_event(raw, expected, alias, environment):
    return published_award_event(raw, expected, alias, environment, "do")
