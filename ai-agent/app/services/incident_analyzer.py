"""Clean service interface for Member 2's backend integration."""

from typing import Any, Dict, Union
from app.schemas import IncidentAnalysisRequest, IncidentAnalysisResponse
from app.services.ai_orchestrator import ai_orchestrator


def analyze_incident(
    incident_data: Union[IncidentAnalysisRequest, Dict[str, Any]]
) -> IncidentAnalysisResponse:
    """Analyze an incident and return a validated IncidentAnalysisResponse."""
    if isinstance(incident_data, dict):
        request = IncidentAnalysisRequest(**incident_data)
    else:
        request = incident_data
    return ai_orchestrator.analyze(request)
