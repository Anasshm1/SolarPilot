"""Application exceptions. Pages catch them and fall back to manual entry."""


class SolarPilotError(Exception):
    """Base class for all SolarPilot errors."""


class LLMError(SolarPilotError):
    """API down, timeout, or invalid JSON after retry."""


class UnreadableImageError(SolarPilotError):
    """Blurry photo or not a STEG bill."""


class ValidationError(SolarPilotError):
    """Value out of range (e.g. kWh <= 0)."""
