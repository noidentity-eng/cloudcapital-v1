"""Two-stage forecast logic for cost projections."""

import statistics
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import structlog

logger = structlog.get_logger()


class ForecastEngine:
    """Two-stage forecast engine with stability caps."""
    
    def __init__(self, stability_cap_pct: float = 25.0, ema_alpha: float = 0.3):
        self.stability_cap_pct = stability_cap_pct
        self.ema_alpha = ema_alpha
    
    def calculate_forecast(self, 
                          mtd_cost: float, 
                          day_index: int, 
                          days_in_month: int,
                          historical_data: List[Dict[str, Any]]) -> float:
        """
        Calculate two-stage forecast for end of month.
        
        Args:
            mtd_cost: Month-to-date cost
            day_index: Current day of month (1-based)
            days_in_month: Total days in current month
            historical_data: List of historical same-day costs for trailing months
            
        Returns:
            Forecasted end-of-month cost
        """
        try:
            # Stage 1: Pro-rata to EOM
            pro_rata_forecast = self._calculate_pro_rata(mtd_cost, day_index, days_in_month)
            
            # Stage 2: Stability cap
            stability_cap_forecast = self._calculate_stability_cap(
                pro_rata_forecast, historical_data, day_index
            )
            
            # Apply EMA blend if needed
            final_forecast = self._apply_ema_blend(
                pro_rata_forecast, stability_cap_forecast, historical_data
            )
            
            logger.info("Forecast calculated", 
                       mtd_cost=mtd_cost,
                       day_index=day_index,
                       pro_rata=pro_rata_forecast,
                       stability_cap=stability_cap_forecast,
                       final=final_forecast)
            
            return final_forecast
            
        except Exception as e:
            logger.error("Forecast calculation failed", error=str(e))
            # Fallback to simple pro-rata
            return self._calculate_pro_rata(mtd_cost, day_index, days_in_month)
    
    def _calculate_pro_rata(self, mtd_cost: float, day_index: int, days_in_month: int) -> float:
        """Calculate pro-rata forecast to end of month."""
        if day_index <= 0 or day_index > days_in_month:
            return mtd_cost
        
        # Pro-rata: mtd / day_index * days_in_month
        return (mtd_cost / day_index) * days_in_month
    
    def _calculate_stability_cap(self, 
                                pro_rata_forecast: float, 
                                historical_data: List[Dict[str, Any]], 
                                day_index: int) -> float:
        """Calculate stability cap based on historical same-day averages."""
        if not historical_data or len(historical_data) < 3:
            return pro_rata_forecast
        
        try:
            # Get same-day historical costs (last 3 months)
            same_day_costs = []
            for data_point in historical_data[-3:]:  # Last 3 months
                if data_point.get('day_index') == day_index:
                    same_day_costs.append(data_point.get('cost', 0))
            
            if len(same_day_costs) < 2:
                return pro_rata_forecast
            
            # Calculate trailing 3-month same-day average
            avg_same_day = statistics.mean(same_day_costs)
            
            # Apply stability cap (±25% of historical average)
            cap_min = avg_same_day * (1 - self.stability_cap_pct / 100)
            cap_max = avg_same_day * (1 + self.stability_cap_pct / 100)
            
            # Clamp pro-rata forecast to stability cap
            capped_forecast = max(cap_min, min(pro_rata_forecast, cap_max))
            
            logger.debug("Stability cap applied", 
                        pro_rata=pro_rata_forecast,
                        avg_same_day=avg_same_day,
                        cap_min=cap_min,
                        cap_max=cap_max,
                        capped=capped_forecast)
            
            return capped_forecast
            
        except Exception as e:
            logger.error("Stability cap calculation failed", error=str(e))
            return pro_rata_forecast
    
    def _apply_ema_blend(self, 
                        pro_rata: float, 
                        stability_cap: float, 
                        historical_data: List[Dict[str, Any]]) -> float:
        """Apply EMA blend between pro-rata and stability cap."""
        if not historical_data:
            return stability_cap
        
        try:
            # Calculate EMA of recent forecasts
            recent_forecasts = [data.get('forecast', 0) for data in historical_data[-5:]]
            if not recent_forecasts:
                return stability_cap
            
            # Simple EMA calculation
            ema_forecast = recent_forecasts[0]
            for forecast in recent_forecasts[1:]:
                ema_forecast = self.ema_alpha * forecast + (1 - self.ema_alpha) * ema_forecast
            
            # Blend between stability cap and EMA
            blended_forecast = (0.7 * stability_cap + 0.3 * ema_forecast)
            
            logger.debug("EMA blend applied", 
                        pro_rata=pro_rata,
                        stability_cap=stability_cap,
                        ema_forecast=ema_forecast,
                        blended=blended_forecast)
            
            return blended_forecast
            
        except Exception as e:
            logger.error("EMA blend calculation failed", error=str(e))
            return stability_cap


class HistoricalDataProcessor:
    """Process historical cost data for forecasting."""
    
    def __init__(self):
        self.forecast_engine = ForecastEngine()
    
    def process_historical_data(self, 
                               cost_data: List[Dict[str, Any]], 
                               current_date: datetime) -> List[Dict[str, Any]]:
        """
        Process historical cost data for forecasting.
        
        Args:
            cost_data: Raw cost data from Cost Explorer
            current_date: Current date for calculations
            
        Returns:
            Processed historical data with day_index and forecasts
        """
        try:
            processed_data = []
            
            for data_point in cost_data:
                # Extract date and cost
                date_str = data_point.get('date', '')
                cost = float(data_point.get('cost', 0))
                
                if not date_str:
                    continue
                
                # Parse date and calculate day index
                try:
                    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                    day_index = date_obj.day
                    days_in_month = self._get_days_in_month(date_obj)
                except ValueError:
                    continue
                
                # Calculate forecast for this data point
                # (This would be the forecast that was made on this day)
                forecast = self.forecast_engine._calculate_pro_rata(
                    cost, day_index, days_in_month
                )
                
                processed_data.append({
                    'date': date_str,
                    'cost': cost,
                    'day_index': day_index,
                    'days_in_month': days_in_month,
                    'forecast': forecast
                })
            
            # Sort by date
            processed_data.sort(key=lambda x: x['date'])
            
            logger.info("Historical data processed", 
                       count=len(processed_data),
                       date_range=f"{processed_data[0]['date']} to {processed_data[-1]['date']}" if processed_data else "none")
            
            return processed_data
            
        except Exception as e:
            logger.error("Historical data processing failed", error=str(e))
            return []
    
    def _get_days_in_month(self, date_obj: datetime) -> int:
        """Get number of days in the month for a given date."""
        if date_obj.month == 12:
            next_month = date_obj.replace(year=date_obj.year + 1, month=1, day=1)
        else:
            next_month = date_obj.replace(month=date_obj.month + 1, day=1)
        
        last_day = next_month - timedelta(days=1)
        return last_day.day


# Global instance
forecast_engine = ForecastEngine()
historical_processor = HistoricalDataProcessor()
