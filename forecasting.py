import pandas as pd
import numpy as np

def simple_forecast(ts, future_days=30, window=7):
    """Simple forecasting using moving average + trend line."""
    if len(ts) < window:
        avg = ts.mean()
        forecast = pd.Series([avg] * future_days)
        return forecast, "stable", f"Limited data. Average demand: {avg:.1f} units/day", "green"

    ma = ts.rolling(window=window, min_periods=1).mean()
    recent_data = ts.tail(window * 2)
    slope = np.polyfit(np.arange(len(recent_data)), recent_data.values, 1)[0] if len(recent_data) > 1 else 0
    last_ma = ma.iloc[-1]
    forecast_values = [max(0, last_ma + slope * (i + 1)) for i in range(future_days)]
    forecast = pd.Series(forecast_values)
    avg_forecast = forecast.mean()

    recent_avg = ts.tail(window).mean()
    older_avg = ts.tail(window * 2).head(window).mean() if len(ts) >= window * 2 else recent_avg
    if recent_avg > older_avg * 1.1:
        trend, trend_emoji, color, reason = "rising", "↑", "orange", "increasing demand"
    elif recent_avg < older_avg * 0.9:
        trend, trend_emoji, color, reason = "falling", "↓", "red", "decreasing demand"
    else:
        trend, trend_emoji, color, reason = "stable", "→", "green", "steady demand"

    seasonal_note = " (weekly pattern detected)" if len(ts) >= 30 and ts.tail(30).groupby(ts.tail(30).index.dayofweek).mean().max() / max(ts.tail(30).groupby(ts.tail(30).index.dayofweek).mean().min(), 1e-6) > 1.3 else ""
    explanation = f"Next {future_days} days demand: {trend_emoji} {trend} ({reason}){seasonal_note}, avg {avg_forecast:.1f} units/day"
    return forecast, trend, explanation, color

def get_forecast_summary(ts, forecast, trend, color):
    forecast_mean, forecast_std = forecast.mean(), forecast.std()
    forecast_max, forecast_min = forecast.max(), forecast.min()
    if trend == "rising" and forecast_max > ts.mean() * 1.5:
        category, category_color, category_text = "spike", "orange", "⚠️ Demand Spike Expected"
    elif trend == "falling" and forecast_min < ts.mean() * 0.5:
        category, category_color, category_text = "crash", "red", "🔻 Demand Drop Expected"
    else:
        category, category_color, category_text = "stable", "green", "✅ Stable Demand"
    return {'mean': forecast_mean, 'std': forecast_std, 'max': forecast_max, 'min': forecast_min,
            'category': category, 'color': category_color, 'text': category_text}
