from plugins.scurl.models.result_base import ResultBase
from plugins.scurl.heuristics.registry import register


@register(
    name="phishtank",
    category="server",
    severity="high",
    weight=5.0,
    tags=["reputation", "phishing", "phishtank", "verified"],
)
def phishtank(structure: dict) -> ResultBase:
    record = structure.get("phishtank")
    if not record:
        return ResultBase(value=0, normalized=None, details={"available": False})

    return ResultBase(
        value=1.0,
        normalized=1.0,
        details={
            "source": "PhishTank",
            "verified": True,
            "online": True,
            "phish_id": record.get("phish_id"),
            "reported_url": record.get("url"),
            "detail_url": record.get("detail_url"),
            "verification_time": record.get("verification_time"),
            "target": record.get("target"),
        },
    )
