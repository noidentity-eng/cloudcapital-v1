"""Time utility functions for AWS Cost Explorer date ranges."""

from datetime import datetime, timedelta, timezone
from typing import Tuple
import pytz


def month_bounds_utc(dt: datetime) -> Tuple[datetime, datetime]:
    """Get first day of month and today in UTC.
    
    Args:
        dt: Input datetime
        
    Returns:
        Tuple of (first_of_month, today_utc)
    """
    # Ensure we're working in UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=pytz.UTC)
    else:
        dt = dt.astimezone(pytz.UTC)
    
    # First day of current month
    first_of_month = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Today in UTC
    today_utc = datetime.now(pytz.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    
    return first_of_month, today_utc


def prev_month_same_day_window(dt: datetime) -> Tuple[datetime, datetime]:
    """Get date range for same day last month.
    
    Args:
        dt: Input datetime
        
    Returns:
        Tuple of (first_of_prev_month, same_day_prev_month)
    """
    # Ensure we're working in UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=pytz.UTC)
    else:
        dt = dt.astimezone(pytz.UTC)
    
    # Calculate previous month
    if dt.month == 1:
        prev_month = dt.replace(year=dt.year - 1, month=12)
    else:
        prev_month = dt.replace(month=dt.month - 1)
    
    # First day of previous month
    first_of_prev_month = prev_month.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Same day of previous month (handle edge cases like Feb 29)
    try:
        same_day_prev_month = prev_month.replace(day=dt.day, hour=0, minute=0, second=0, microsecond=0)
    except ValueError:
        # Handle cases like Feb 29 -> Feb 28
        same_day_prev_month = prev_month.replace(day=28, hour=0, minute=0, second=0, microsecond=0)
    
    return first_of_prev_month, same_day_prev_month


def yesterday_window(dt: datetime) -> Tuple[datetime, datetime]:
    """Get yesterday's date range.
    
    Args:
        dt: Input datetime
        
    Returns:
        Tuple of (yesterday_start, yesterday_end)
    """
    # Ensure we're working in UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=pytz.UTC)
    else:
        dt = dt.astimezone(pytz.UTC)
    
    yesterday = dt - timedelta(days=1)
    yesterday_start = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_end = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    return yesterday_start, yesterday_end


def last_30d_before(date: datetime) -> Tuple[datetime, datetime]:
    """Get 30-day window ending before the given date.
    
    Args:
        date: End date (exclusive)
        
    Returns:
        Tuple of (start_date, end_date)
    """
    # Ensure we're working in UTC
    if date.tzinfo is None:
        date = date.replace(tzinfo=pytz.UTC)
    else:
        date = date.astimezone(pytz.UTC)
    
    end_date = date - timedelta(days=1)  # Day before the given date
    start_date = end_date - timedelta(days=29)  # 30 days total
    
    start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    return start_date, end_date


def now_utc_iso() -> str:
    """Get current UTC time as ISO8601 string with Z suffix."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def minus_one_second_iso(iso_end: str) -> str:
    """Subtract one second from ISO8601 timestamp.
    
    Args:
        iso_end: ISO8601 timestamp like "2025-09-16T00:00:00Z"
        
    Returns:
        ISO8601 timestamp with one second subtracted
    """
    dt = datetime.fromisoformat(iso_end.replace("Z", "+00:00"))
    return (dt - timedelta(seconds=1)).replace(tzinfo=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

