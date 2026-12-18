"""Recommendation service using the Strategy Pattern for FR-33."""

import re
from abc import ABC, abstractmethod
from datetime import date, datetime


def _parse_terms(text):
    """Split comma-separated text into unique non-empty terms, preserving order."""
    seen = set()
    terms = []
    for raw in (text or "").split(","):
        cleaned = " ".join(raw.split())
        key = cleaned.casefold()
        if cleaned and key not in seen:
            seen.add(key)
            terms.append(cleaned)
    return terms


def _parse_words(text):
    """Split free text into unique lowercase words of length >= 2."""
    words = re.findall(r"[A-Za-z0-9_+#.-]+", (text or "").casefold())
    return {w for w in words if len(w) >= 2}


def _term_in_text(term, text_lower, text_words):
    """Check whether a phrase or single-word term matches listing text."""
    term_lower = term.casefold()
    if " " in term_lower:
        return term_lower in text_lower
    return term_lower in text_words


def _deadline_sort_key(deadline):
    if isinstance(deadline, datetime):
        return deadline.date()
    if isinstance(deadline, date):
        return deadline
    return date.max


class RecommendationStrategy(ABC):
    """Abstract base class for opportunity recommendation strategies."""

    key = ""
    label = ""
    description = ""

    @abstractmethod
    def score(self, student_profile, opportunity_item):
        """Return (int_score, list_of_matched_labels) for one opportunity."""


class SkillMatchStrategy(RecommendationStrategy):
    """Rank opportunities by percentage of required skills matched by the student."""

    key = "skills"
    label = "Skill match"
    description = "Ranks open opportunities by overlap between your skills and required skills."

    def score(self, student_profile, opportunity_item):
        opp = opportunity_item["opportunity"]
        student_terms = {t.casefold() for t in _parse_terms(student_profile.skills)}
        required_terms = _parse_terms(opp.required_skills)
        if not student_terms or not required_terms:
            return 0, []

        matched = [req for req in required_terms if req.casefold() in student_terms]
        if not matched:
            return 0, []

        percent = round(100 * len(matched) / len(required_terms))
        return percent, matched


class ProfileMatchStrategy(RecommendationStrategy):
    """Rank opportunities using student skills, career interests, and study program."""

    key = "profile"
    label = "Skills & interests"
    description = "Combines your skills, interests, and study program with each listing."

    def score(self, student_profile, opportunity_item):
        opp = opportunity_item["opportunity"]
        student_skills = {t.casefold() for t in _parse_terms(student_profile.skills)}
        required_terms = _parse_terms(opp.required_skills)

        matched_labels = []
        matched_keys = set()
        points = 0

        for req in required_terms:
            key = req.casefold()
            if key in student_skills and key not in matched_keys:
                matched_keys.add(key)
                matched_labels.append(req)
                points += 20

        listing_text = " ".join(
            part for part in (opp.title, opp.description, opp.required_skills) if part
        )
        listing_lower = listing_text.casefold()
        listing_words = _parse_words(listing_text)

        profile_terms = _parse_terms(student_profile.interests)
        program = " ".join((student_profile.program or "").split())
        if program:
            profile_terms.append(program)

        for term in profile_terms:
            key = term.casefold()
            if key in matched_keys:
                continue
            if _term_in_text(term, listing_lower, listing_words):
                matched_keys.add(key)
                matched_labels.append(term)
                points += 10

        return min(points, 100), matched_labels


STRATEGIES = {
    SkillMatchStrategy.key: SkillMatchStrategy,
    ProfileMatchStrategy.key: ProfileMatchStrategy,
}

STRATEGY_OPTIONS = (
    (SkillMatchStrategy.key, SkillMatchStrategy.label),
    (ProfileMatchStrategy.key, ProfileMatchStrategy.label),
)


def get_recommendation_strategy(name="skills"):
    """Return a strategy instance for the given key, defaulting to SkillMatchStrategy."""
    strategy_cls = STRATEGIES.get((name or "").strip().lower(), SkillMatchStrategy)
    return strategy_cls()


class OpportunityRecommender:
    """Context class that uses a RecommendationStrategy to rank opportunities."""

    def __init__(self, strategy=None):
        self.strategy = strategy or SkillMatchStrategy()

    def set_strategy(self, strategy):
        """Switch the active recommendation strategy."""
        self.strategy = strategy

    def recommend(self, student_profile, opportunity_items, exclude_ids=None, limit=10):
        """Filter, score, and sort open opportunities for a student."""
        excluded = set(exclude_ids or ())
        scored = []

        for item in opportunity_items:
            opp = item["opportunity"]
            if not opp.is_open() or opp.opportunity_id in excluded:
                continue

            match_score, matched = self.strategy.score(student_profile, item)
            if match_score > 0:
                scored.append({
                    "opportunity": opp,
                    "organization": item["organization"],
                    "score": match_score,
                    "matched_skills": matched,
                })

        scored.sort(
            key=lambda entry: (
                -entry["score"],
                _deadline_sort_key(entry["opportunity"].deadline),
                entry["opportunity"].opportunity_id,
            )
        )
        return scored[:limit]
