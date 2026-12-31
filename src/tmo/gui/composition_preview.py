"""Lightweight deterministic preview of the available composition, using Qt."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QFont, QPen

from tmo.domain.temporal_media import TemporalMediaComposition


def render_preview(composition: TemporalMediaComposition) -> QImage:
    """Render a labeled composition preview. This image is never factual evidence."""
    image = QImage(960, 520, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("#101722"))
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#30435d"), 2))
        painter.setBrush(QColor("#192435"))
        painter.drawRoundedRect(QRectF(20, 20, 920, 480), 16, 16)
        def text(value, rect, size, color, bold=False):
            font = QFont("Segoe UI", size)
            font.setBold(bold)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine,
                             painter.fontMetrics().elidedText(value, Qt.ElideRight, int(rect.width())))
        text("TEMPORAL MEDIA COMPOSITION", QRectF(44, 34, 850, 28), 11, "#55ddcb", True)
        text(composition.branch + "  ·  Version " + str(composition.version) + "  ·  " + composition.state.value,
             QRectF(44, 64, 850, 38), 20, "#f5f8ff", True)
        text(composition.source_url, QRectF(44, 107, 865, 28), 12, "#aabbd1")
        painter.setPen(QPen(QColor("#40546e"), 2, Qt.DashLine))
        painter.setBrush(QColor("#141e2c"))
        painter.drawRoundedRect(QRectF(44, 151, 872, 232), 10, 10)
        states = ", ".join(sorted({node.state.value for node in composition.nodes}))
        text("Media dependency · " + states, QRectF(68, 190, 800, 38), 19, "#75eadb", True)
        text("Composition preview — not a factual screenshot", QRectF(68, 234, 800, 32), 13, "#aabbd1")
        text("Target UTC  " + composition.target_utc.isoformat(), QRectF(44, 400, 865, 28), 13, "#f5f8ff")
        text("Composition  " + str(composition.composition_id), QRectF(44, 435, 865, 26), 11, "#aabbd1")
    finally:
        painter.end()
    return image
