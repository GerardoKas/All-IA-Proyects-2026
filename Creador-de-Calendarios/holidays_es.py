"""
Holiday management for Spanish regions.
"""
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set

class SpanishHolidays:
    """Manages holidays for Spanish regions."""
    
    def __init__(self, year: Optional[int] = None):
        """Initialize with a specific year or current year if not provided."""
        self.year = year if year is not None else datetime.now().year
        self.regions = {
            'galicia': self._get_galicia_holidays,
            # Add other regions here in the future
        }
    
    def get_holidays(self, region: str = 'galicia') -> Dict[date, str]:
        """Get holidays for the specified region and year."""
        if region.lower() not in self.regions:
            raise ValueError(f"Region '{region}' not supported. Available regions: {', '.join(self.regions.keys())}")
        
        return self.regions[region.lower()]()
    
    def _get_easter_sunday(self) -> date:
        """Calculate Easter Sunday date for the current year using the Meeus/Jones/Butcher algorithm."""
        a = self.year % 19
        b = self.year // 100
        c = self.year % 100
        d = b // 4
        e = b % 4
        f = (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - d - g + 15) % 30
        i = c // 4
        k = c % 4
        l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        month = (h + l - 7 * m + 114) // 31
        day = ((h + l - 7 * m + 114) % 31) + 1
        return date(self.year, month, day)
    
    def _get_holidays_from_easter(self, easter: date) -> Dict[date, str]:
        """Get movable holidays based on Easter Sunday."""
        return {
            easter - timedelta(days=3): "Jueves Santo",
            easter - timedelta(days=2): "Viernes Santo",
            easter: "Domingo de Pascua",
            easter + timedelta(days=39): "Día de la Ascensión",
            easter + timedelta(days=60): "Corpus Christi",
        }
    
    def _get_galicia_holidays(self) -> Dict[date, str]:
        """Get holidays specific to Galicia."""
        easter = self._get_easter_sunday()
        
        # Fixed holidays
        holidays = {
            date(self.year, 1, 1): "Año Nuevo",
            date(self.year, 1, 6): "Día de Reyes",
            date(self.year, 5, 1): "Día del Trabajador",
            date(self.year, 7, 25): "Día Nacional de Galicia",
            date(self.year, 8, 16): "Día de San Roque",
            date(self.year, 10, 12): "Día de la Hispanidad",
            date(self.year, 11, 1): "Día de Todos los Santos",
            date(self.year, 12, 6): "Día de la Constitución",
            date(self.year, 12, 8): "Inmaculada Concepción",
            date(self.year, 12, 25): "Navidad",
        }
        
        # Add movable holidays
        holidays.update(self._get_holidays_from_easter(easter))
        
        # Sort by date
        return dict(sorted(holidays.items()))


def get_holidays_for_region(year: int, region: str = 'galicia') -> Dict[date, str]:
    """Convenience function to get holidays for a specific region and year."""
    return SpanishHolidays(year).get_holidays(region)


def is_holiday(check_date: date, region: str = 'galicia') -> bool:
    """Check if a specific date is a holiday in the given region."""
    holidays = SpanishHolidays(check_date.year).get_holidays(region)
    return check_date in holidays
