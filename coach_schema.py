"""Structured response schema for AI review coaching.

Uses Pydantic v2 when installed so the model can be reused directly in FastAPI
or tooling, and falls back to the identical JSON Schema + strict stdlib
validation when running in a zero-dependency Python environment.
"""
import json

try:
    from pydantic import BaseModel, ConfigDict, Field
    HAS_PYDANTIC = True
except ImportError:
    BaseModel = None
    ConfigDict = None
    Field = None
    HAS_PYDANTIC = False


if HAS_PYDANTIC:
    class CoachTip(BaseModel):
        """One coaching tip grounded in a supplied review example (or id=0)."""
        model_config = ConfigDict(extra='ignore')

        id: int = Field(
            ...,
            ge=0,
            description='Id of a supplied example position, or 0 only when no examples exist.',
        )
        pattern: str = Field(
            default='',
            max_length=80,
            description='Short label for the mistake pattern (e.g. "Undefended piece", "Missed fork").',
        )
        advice: str = Field(
            ...,
            min_length=1,
            max_length=700,
            description='Plain-English explanation citing the evidence and what to notice.',
        )
        habit: str = Field(
            default='',
            max_length=240,
            description='One practical before-moving checklist habit.',
        )

    class CoachPuzzle(BaseModel):
        """One interactive puzzle chosen from the supplied review examples."""
        model_config = ConfigDict(extra='ignore')

        id: int = Field(
            ...,
            ge=1,
            description='Id of a supplied example position to turn into a puzzle.',
        )
        focus: str = Field(
            default='',
            max_length=80,
            description='Short theme label (e.g. "King safety", "Hanging rook").',
        )
        hint: str = Field(
            ...,
            min_length=1,
            max_length=500,
            description='A guiding question about the threat or idea without revealing the move or destination.',
        )

    class CoachResponse(BaseModel):
        """Top-level structured AI response for multi-game review coaching."""
        model_config = ConfigDict(extra='ignore')

        summary: str = Field(
            default='',
            max_length=500,
            description='1-2 sentence overview of the player mistake pattern across the reviewed games.',
        )
        tips: list[CoachTip] = Field(
            default_factory=list,
            max_length=3,
            description='Up to 3 grounded coaching tips. Empty if only puzzles were requested.',
        )
        puzzles: list[CoachPuzzle] = Field(
            default_factory=list,
            max_length=10,
            description='Up to the requested count of distinct puzzle selections. Empty if only tips were requested.',
        )

    COACH_JSON_SCHEMA = CoachResponse.model_json_schema()
else:
    CoachTip = None
    CoachPuzzle = None
    CoachResponse = None
    COACH_JSON_SCHEMA = {
        'type': 'object',
        'properties': {
            'summary': {
                'type': 'string',
                'maxLength': 500,
                'description': '1-2 sentence overview of the player mistake pattern across the reviewed games.',
            },
            'tips': {
                'type': 'array',
                'maxItems': 3,
                'description': 'Up to 3 grounded coaching tips. Empty if only puzzles were requested.',
                'items': {
                    'type': 'object',
                    'properties': {
                        'id': {
                            'type': 'integer',
                            'minimum': 0,
                            'description': 'Id of a supplied example position, or 0 only when no examples exist.',
                        },
                        'pattern': {
                            'type': 'string',
                            'maxLength': 80,
                            'description': 'Short label for the mistake pattern.',
                        },
                        'advice': {
                            'type': 'string',
                            'minLength': 1,
                            'maxLength': 700,
                            'description': 'Plain-English explanation citing the evidence and what to notice.',
                        },
                        'habit': {
                            'type': 'string',
                            'maxLength': 240,
                            'description': 'One practical before-moving checklist habit.',
                        },
                    },
                    'required': ['id', 'advice'],
                    'additionalProperties': False,
                },
            },
            'puzzles': {
                'type': 'array',
                'maxItems': 10,
                'description': 'Up to the requested count of distinct puzzle selections. Empty if only tips were requested.',
                'items': {
                    'type': 'object',
                    'properties': {
                        'id': {
                            'type': 'integer',
                            'minimum': 1,
                            'description': 'Id of a supplied example position to turn into a puzzle.',
                        },
                        'focus': {
                            'type': 'string',
                            'maxLength': 80,
                            'description': 'Short theme label.',
                        },
                        'hint': {
                            'type': 'string',
                            'minLength': 1,
                            'maxLength': 500,
                            'description': 'A guiding question without revealing the move or destination.',
                        },
                    },
                    'required': ['id', 'hint'],
                    'additionalProperties': False,
                },
            },
        },
        'required': ['summary', 'tips', 'puzzles'],
        'additionalProperties': False,
    }


def coach_response_format():
    """OpenAI-compatible structured output parameter."""
    return {
        'type': 'json_schema',
        'json_schema': {
            'name': 'coach_response',
            'schema': COACH_JSON_SCHEMA,
        },
    }


def _clean_text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ''


def parse_coach_response(raw_text):
    """Extract and validate a CoachResponse dict from raw model output.

    Returns dict with keys 'summary', 'tips', 'puzzles' or None if unusable.
    """
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None
    try:
        snippet = raw_text[raw_text.index('{'):raw_text.rindex('}') + 1]
    except ValueError:
        return None
    if HAS_PYDANTIC:
        try:
            model = CoachResponse.model_validate_json(snippet)
            return model.model_dump()
        except Exception:
            pass
    try:
        parsed = json.loads(snippet)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    tips = []
    for item in parsed.get('tips') if isinstance(parsed.get('tips'), list) else []:
        if not isinstance(item, dict):
            continue
        number = item.get('id')
        advice = _clean_text(item.get('advice'), 700)
        if type(number) is not int or number < 0 or not advice:
            continue
        tips.append({
            'id': number,
            'pattern': _clean_text(item.get('pattern'), 80),
            'advice': advice,
            'habit': _clean_text(item.get('habit'), 240),
        })
        if len(tips) >= 3:
            break
    puzzles = []
    for item in parsed.get('puzzles') if isinstance(parsed.get('puzzles'), list) else []:
        if not isinstance(item, dict):
            continue
        number = item.get('id')
        hint = _clean_text(item.get('hint'), 500)
        if type(number) is not int or number < 1 or not hint:
            continue
        puzzles.append({
            'id': number,
            'focus': _clean_text(item.get('focus'), 80),
            'hint': hint,
        })
        if len(puzzles) >= 10:
            break
    return {
        'summary': _clean_text(parsed.get('summary'), 500),
        'tips': tips,
        'puzzles': puzzles,
    }
