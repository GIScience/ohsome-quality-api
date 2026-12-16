def watermark_annotation_gauge(annotation: dict) -> dict:
    """Move a watermark annotation to the bottom center for gauge charts."""
    annotation.update({"x": 0.5, "y": 0.02, "xanchor": "center", "yanchor": "top"})
    return annotation


def watermark_annotation_comparison_indicator(annotation: dict) -> dict:
    """Move the watermark between plot and legend."""
    annotation.update(
        {
            "xref": "paper",
            "x": 0.5,
            "xanchor": "center",
            "yshift": -15,
        }
    )
    return annotation


def watermark_annotation_thematic_accuracy_indicator(annotation: dict) -> dict:
    annotation.update(
        {
            "xref": "paper",
            "x": 0.5,
            "xanchor": "center",
            "yshift": -15,
        }
    )
    return annotation
