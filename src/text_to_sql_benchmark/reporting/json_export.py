"""JSON export for benchmark results."""

import json
import logging
from decimal import Decimal
from pathlib import Path

logger = logging.getLogger(__name__)


class _CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def save_results(
    report_data: dict,
    filepath: str,
):
    """Save benchmark results to JSON file.

    Args:
        report_data: Full report dict from
            TextToSQLBenchmark.get_report_data().
        filepath: Output file path.
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w") as f:
        json.dump(
            report_data,
            f,
            indent=2,
            cls=_CustomEncoder,
        )

    logger.info("Results saved to %s", filepath)
