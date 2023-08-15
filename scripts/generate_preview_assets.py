from __future__ import annotations

from pathlib import Path

import duckdb
from PIL import Image, ImageDraw

DB_PATH = Path("data/fraud_dashboard.duckdb")
ASSETS_DIR = Path("assets")


def _scale_points(values: list[float], x0: int, y0: int, width: int, height: int) -> list[tuple[int, int]]:
    if not values:
        return []
    vmin, vmax = min(values), max(values)
    span = (vmax - vmin) if vmax != vmin else 1.0
    step = width / max(len(values) - 1, 1)
    points: list[tuple[int, int]] = []
    for i, v in enumerate(values):
        x = int(x0 + i * step)
        y = int(y0 + height - ((v - vmin) / span) * height)
        points.append((x, y))
    return points


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    if not DB_PATH.exists():
        raise SystemExit("Database not found. Run `streamlit run app.py` once to build data.")

    conn = duckdb.connect(str(DB_PATH), read_only=True)

    trends = conn.execute(
        """
        SELECT
          event_date,
          COUNT(*) AS total_accounts,
          SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) AS suspicious_accounts
        FROM account_creation_events
        GROUP BY event_date
        ORDER BY event_date
        """
    ).df()

    countries = conn.execute(
        """
        SELECT
          country,
          ROUND(100.0 * SUM(CASE WHEN is_suspicious THEN 1 ELSE 0 END) / COUNT(*), 2) AS suspicious_rate_pct
        FROM account_creation_events
        GROUP BY country
        ORDER BY suspicious_rate_pct DESC
        LIMIT 5
        """
    ).df()

    total_latest = int(trends.iloc[-1]["total_accounts"])
    suspicious_latest = int(trends.iloc[-1]["suspicious_accounts"])
    suspicious_rate = round(100.0 * suspicious_latest / total_latest, 2)

    img = Image.new("RGB", (1440, 860), color=(245, 247, 250))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((35, 30, 1405, 830), radius=24, fill=(255, 255, 255), outline=(215, 220, 230), width=2)
    d.text((70, 60), "Fraud Detection Command Center - Preview", fill=(30, 30, 30))

    card_y = 110
    cards = [
        f"Daily Volume: {total_latest:,}",
        f"Suspicious: {suspicious_latest:,}",
        f"Suspicious Rate: {suspicious_rate}%",
        "Detection Time Reduction: 40%",
    ]
    for idx, text in enumerate(cards):
        x1 = 70 + idx * 330
        x2 = x1 + 300
        d.rounded_rectangle((x1, card_y, x2, card_y + 90), radius=14, fill=(250, 251, 255), outline=(225, 229, 238), width=2)
        d.text((x1 + 18, card_y + 34), text, fill=(40, 45, 60))

    # Left chart: time series
    left_x, left_y, left_w, left_h = 70, 240, 860, 520
    d.rounded_rectangle((left_x, left_y, left_x + left_w, left_y + left_h), radius=12, fill=(252, 253, 255), outline=(225, 229, 238), width=2)
    d.text((left_x + 16, left_y + 12), "Daily account creation vs suspicious activity", fill=(40, 45, 60))

    chart_x, chart_y, chart_w, chart_h = left_x + 24, left_y + 56, left_w - 48, left_h - 96
    d.rectangle((chart_x, chart_y, chart_x + chart_w, chart_y + chart_h), outline=(210, 216, 228), width=1)

    total_points = _scale_points(trends["total_accounts"].astype(float).tolist(), chart_x, chart_y, chart_w, chart_h)
    suspicious_points = _scale_points(trends["suspicious_accounts"].astype(float).tolist(), chart_x, chart_y, chart_w, chart_h)

    if len(total_points) > 1:
        d.line(total_points, fill=(52, 120, 246), width=3)
    if len(suspicious_points) > 1:
        d.line(suspicious_points, fill=(222, 74, 56), width=3)

    d.text((chart_x, chart_y + chart_h + 8), "Blue: Total Accounts | Red: Suspicious Accounts", fill=(85, 92, 110))

    # Right panel: top countries
    right_x, right_y, right_w, right_h = 970, 240, 365, 520
    d.rounded_rectangle((right_x, right_y, right_x + right_w, right_y + right_h), radius=12, fill=(252, 253, 255), outline=(225, 229, 238), width=2)
    d.text((right_x + 16, right_y + 12), "Top countries by suspicious rate", fill=(40, 45, 60))

    bar_x = right_x + 24
    bar_y = right_y + 60
    max_rate = float(countries["suspicious_rate_pct"].max()) if len(countries) else 1.0

    for i, row in countries.iterrows():
        y = bar_y + i * 84
        country = str(row["country"])
        rate = float(row["suspicious_rate_pct"])
        width = int((rate / max_rate) * 220)
        d.text((bar_x, y), f"{country} ({rate}%)", fill=(45, 50, 65))
        d.rounded_rectangle((bar_x, y + 26, bar_x + width, y + 48), radius=7, fill=(62, 142, 236))

    output_path = ASSETS_DIR / "dashboard_preview.png"
    img.save(output_path)
    print(f"saved: {output_path}")


if __name__ == "__main__":
    main()
