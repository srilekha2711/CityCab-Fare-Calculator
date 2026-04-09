"""
Features:
- Dynamic pricing engine with surge multipliers
- Promo code system with validation
- Ride history tracking and analytics
- Receipt generation (screen & file)
- Multi-ride session support
- Distance-based minimum fare logic
- Professional error handling and logging
"""
import json
import os
from datetime import datetime
from typing import Dict, Tuple, Optional, List
class Colors:
    """ANSI color codes for terminal output styling."""
    HEADER='\033[95m'
    BLUE='\033[94m'
    CYAN='\033[96m'
    GREEN='\033[92m'
    YELLOW='\033[93m'
    RED='\033[91m'
    BOLD='\033[1m'
    UNDERLINE='\033[4m'
    END='\033[0m'

class PromoCode:
    """Promo code management system."""

    VALID_CODES = {
        'FIRST50': {'discount': 0.50, 'description': '50% off first ride', 'max_discount': 100},
        'PEAK20': {'discount': 0.20, 'description': '20% off peak hours', 'peak_only': True},
        'SAVE15': {'discount': 0.15, 'description': '15% off any ride', 'max_discount': 75},
        'VIP30': {'discount': 0.30, 'description': '30% VIP discount', 'max_discount': 150},
    }

    @classmethod
    def validate(cls, code: str, is_surge: bool = False) -> Optional[Dict]:
        """Validate promo code and return discount details."""
        code = code.upper().strip()
        if code in cls.VALID_CODES:
            promo = cls.VALID_CODES[code]
            # Check if peak-only promo is used during non-peak hours
            if promo.get('peak_only', False) and not is_surge:
                return None
            return promo
        return None


class VehicleConfig:
    """Vehicle configuration and rate management."""

    VEHICLES = {
        'economy': {
            'rate_per_km': 10,
            'base_fare': 20,
            'min_fare': 50,
            'capacity': '4 passengers',
            'description': 'Affordable rides for daily commute'
        },
        'premium': {
            'rate_per_km': 18,
            'base_fare': 40,
            'min_fare': 100,
            'capacity': '4 passengers',
            'description': 'Comfortable sedans with premium service'
        },
        'suv': {
            'rate_per_km': 25,
            'base_fare': 60,
            'min_fare': 150,
            'capacity': '6 passengers',
            'description': 'Spacious SUVs for groups and families'
        }
    }

    @classmethod
    def get_rate(cls, vehicle_type: str) -> Optional[float]:
        """Get rate per km for vehicle type."""
        return cls.VEHICLES.get(vehicle_type, {}).get('rate_per_km')

    @classmethod
    def get_config(cls, vehicle_type: str) -> Optional[Dict]:
        """Get complete configuration for vehicle type."""
        return cls.VEHICLES.get(vehicle_type)

    @classmethod
    def list_vehicles(cls) -> List[str]:
        """Get list of available vehicle types."""
        return list(cls.VEHICLES.keys())


class SurgePricing:
    """Dynamic surge pricing engine."""

    SURGE_RULES = {
        'peak_hours': {'hours': range(17, 21), 'multiplier': 1.5},
        'morning_rush': {'hours': range(7, 10), 'multiplier': 1.3},
        'late_night': {'hours': range(0, 6), 'multiplier': 1.2},
    }

    @classmethod
    def calculate_multiplier(cls, hour: int) -> Tuple[float, str]:
        """
        Calculate surge multiplier based on hour.
        Returns: (multiplier, reason)
        """
        for rule_name, rule in cls.SURGE_RULES.items():
            if hour in rule['hours']:
                return rule['multiplier'], rule_name.replace('_', ' ').title()
        return 1.0, 'No surge'


class Ride:
    """Represents a single ride with all calculation logic."""

    def __init__(self, distance_km: float, vehicle_type: str, hour: int, promo_code: str = None):
        self.distance_km = distance_km
        self.vehicle_type = vehicle_type
        self.hour = hour
        self.promo_code = promo_code
        self.timestamp = datetime.now()

        # Calculated values
        self.vehicle_config = VehicleConfig.get_config(vehicle_type)
        self.surge_multiplier, self.surge_reason = SurgePricing.calculate_multiplier(hour)
        self.is_surge = self.surge_multiplier > 1.0

        # Fare calculation
        self._calculate_fare()

    def _calculate_fare(self):
        """Calculate all fare components."""
        if not self.vehicle_config:
            self.is_valid = False
            return

        self.is_valid = True

        # Base calculation
        self.base_fare = self.vehicle_config['base_fare']
        self.distance_fare = self.distance_km * self.vehicle_config['rate_per_km']
        self.subtotal = self.base_fare + self.distance_fare

        # Apply surge
        self.surge_amount = self.subtotal * (self.surge_multiplier - 1)
        self.total_after_surge = self.subtotal + self.surge_amount

        # Apply promo code
        self.discount_amount = 0
        self.promo_details = None

        if self.promo_code:
            promo = PromoCode.validate(self.promo_code, self.is_surge)
            if promo:
                self.promo_details = promo
                discount = self.total_after_surge * promo['discount']
                max_discount = promo.get('max_discount', float('inf'))
                self.discount_amount = min(discount, max_discount)

        # Final total
        self.final_total = self.total_after_surge - self.discount_amount

        # Check minimum fare
        min_fare = self.vehicle_config['min_fare']
        if self.final_total < min_fare:
            self.min_fare_applied = True
            self.final_total = min_fare
        else:
            self.min_fare_applied = False

    def get_receipt_data(self) -> Dict:
        """Get structured receipt data."""
        return {
            'timestamp': self.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'vehicle_type': self.vehicle_type,
            'distance': self.distance_km,
            'hour': self.hour,
            'base_fare': self.base_fare,
            'distance_fare': self.distance_fare,
            'subtotal': self.subtotal,
            'surge_multiplier': self.surge_multiplier,
            'surge_reason': self.surge_reason,
            'surge_amount': self.surge_amount,
            'total_after_surge': self.total_after_surge,
            'promo_code': self.promo_code,
            'discount_amount': self.discount_amount,
            'min_fare_applied': self.min_fare_applied,
            'final_total': self.final_total
        }


class RideHistory:
    """Manages ride history and analytics."""

    def __init__(self, filename: str = 'ride_history.json'):
        self.filename = filename
        self.rides: List[Ride] = []

    def add_ride(self, ride: Ride):
        """Add a ride to history."""
        self.rides.append(ride)

    def save_to_file(self):
        """Save ride history to JSON file."""
        try:
            data = [ride.get_receipt_data() for ride in self.rides]
            with open(self.filename, 'w') as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            print(f"{Colors.RED}Error saving history: {e}{Colors.END}")
            return False

    def get_analytics(self) -> Dict:
        """Calculate session analytics."""
        if not self.rides:
            return {}

        total_distance = sum(r.distance_km for r in self.rides)
        total_amount = sum(r.final_total for r in self.rides)
        total_savings = sum(r.discount_amount for r in self.rides)

        return {
            'total_rides': len(self.rides),
            'total_distance': total_distance,
            'total_amount': total_amount,
            'total_savings': total_savings,
            'average_fare': total_amount / len(self.rides)
        }


class ReceiptPrinter:
    """Professional receipt generation."""

    @staticmethod
    def print_screen_receipt(ride: Ride):
        """Print formatted receipt to screen."""
        w = 60  # Width

        print(f"\n{Colors.CYAN}{'=' * w}{Colors.END}")
        print(f"{Colors.BOLD}{Colors.BLUE}{'CITYCAB RIDE RECEIPT'.center(w)}{Colors.END}")
        print(f"{Colors.CYAN}{'=' * w}{Colors.END}")

        print(f"\n{Colors.BOLD}Booking Details:{Colors.END}")
        print(f"  Date & Time:      {ride.timestamp.strftime('%d %b %Y, %I:%M %p')}")
        print(f"  Vehicle Type:     {ride.vehicle_type}")
        print(f"  Distance:         {ride.distance_km} km")
        print(f"  Trip Hour:        {ride.hour}:00 hrs")

        print(f"\n{Colors.BOLD}Fare Breakdown:{Colors.END}")
        print(f"  Base Fare:                    ₹{ride.base_fare:>8.2f}")
        print(f"  Distance Charge:              ₹{ride.distance_fare:>8.2f}")
        print(f"  {'-' * w}")
        print(f"  Subtotal:                     ₹{ride.subtotal:>8.2f}")

        if ride.surge_multiplier > 1.0:
            print(f"\n{Colors.YELLOW}  ⚡ Surge Pricing ({ride.surge_reason}){Colors.END}")
            print(f"  Multiplier: {ride.surge_multiplier}x         ₹{ride.surge_amount:>8.2f}")
            print(f"  Total After Surge:            ₹{ride.total_after_surge:>8.2f}")

        if ride.discount_amount > 0:
            print(f"\n{Colors.GREEN}  🎉 Promo Code: {ride.promo_code}{Colors.END}")
            print(f"  {ride.promo_details['description']}")
            print(f"  Discount:                    -₹{ride.discount_amount:>8.2f}")

        if ride.min_fare_applied:
            print(f"\n{Colors.YELLOW}  ℹ️  Minimum Fare Applied{Colors.END}")

        print(f"\n{Colors.BOLD}{Colors.GREEN}  {'TOTAL AMOUNT:'.ljust(30)} ₹{ride.final_total:>8.2f}{Colors.END}")
        print(f"{Colors.CYAN}{'=' * w}{Colors.END}\n")

    @staticmethod
    def save_receipt_file(ride: Ride, filename: str = None):
        """Save receipt to text file."""
        if filename is None:
            filename = f"receipt_{ride.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"

        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 60 + "\n")
                f.write("CITYCAB RIDE RECEIPT\n".center(60))
                f.write("=" * 60 + "\n\n")

                f.write("Booking Details:\n")
                f.write(f"  Date & Time:      {ride.timestamp.strftime('%d %b %Y, %I:%M %p')}\n")
                f.write(f"  Vehicle Type:     {ride.vehicle_type}\n")
                f.write(f"  Distance:         {ride.distance_km} km\n")
                f.write(f"  Trip Hour:        {ride.hour}:00 hrs\n\n")

                f.write("Fare Breakdown:\n")
                f.write(f"  Base Fare:                    ₹{ride.base_fare:>8.2f}\n")
                f.write(f"  Distance Charge:              ₹{ride.distance_fare:>8.2f}\n")
                f.write(f"  {'-' * 60}\n")
                f.write(f"  Subtotal:                     ₹{ride.subtotal:>8.2f}\n")

                if ride.surge_multiplier > 1.0:
                    f.write(f"\n  Surge Pricing ({ride.surge_reason})\n")
                    f.write(f"  Multiplier: {ride.surge_multiplier}x         ₹{ride.surge_amount:>8.2f}\n")
                    f.write(f"  Total After Surge:            ₹{ride.total_after_surge:>8.2f}\n")

                if ride.discount_amount > 0:
                    f.write(f"\n  Promo Code: {ride.promo_code}\n")
                    f.write(f"  {ride.promo_details['description']}\n")
                    f.write(f"  Discount:                    -₹{ride.discount_amount:>8.2f}\n")

                if ride.min_fare_applied:
                    f.write(f"\n  Minimum Fare Applied\n")

                f.write(f"\n  TOTAL AMOUNT:                 ₹{ride.final_total:>8.2f}\n")
                f.write("=" * 60 + "\n")
                f.write("\nThank you for choosing CityCab!\n")
                f.write("Safe travels!\n")

            return filename
        except Exception as e:
            print(f"{Colors.RED}Error saving receipt: {e}{Colors.END}")
            return None


class FareCalcApp:
    """Main application controller."""

    def __init__(self):
        self.history = RideHistory()
        self.session_active = True

    def print_header(self):
        """Print application header."""
        print(f"\n{Colors.BOLD}{Colors.CYAN}")
        print("=" * 60)
        print("CITYCAB FARECALC SYSTEM ".center(60))
        print("Professional Fare Calculator".center(60))
        print("=" * 60)
        print(f"{Colors.END}")

    def display_vehicle_menu(self):
        """Display available vehicles with details."""
        print(f"\n{Colors.BOLD}Available Vehicle Types:{Colors.END}")
        print(f"{Colors.CYAN}{'─' * 60}{Colors.END}")

        for v_type, config in VehicleConfig.VEHICLES.items():
            print(f"\n{Colors.BOLD}{Colors.GREEN}► {v_type}{Colors.END}")
            print(f"  Rate:        ₹{config['rate_per_km']}/km + ₹{config['base_fare']} base fare")
            print(f"  Minimum:     ₹{config['min_fare']}")
            print(f"  Capacity:    {config['capacity']}")
            print(f"  {Colors.CYAN}{config['description']}{Colors.END}")

        print(f"{Colors.CYAN}{'─' * 60}{Colors.END}")

    def display_promo_codes(self):
        """Display available promo codes."""
        print(f"\n{Colors.YELLOW}💰 Available Promo Codes:{Colors.END}")
        for code, details in PromoCode.VALID_CODES.items():
            peak_tag = " (Peak Hours Only)" if details.get('peak_only') else ""
            print(f"  • {Colors.BOLD}{code}{Colors.END}: {details['description']}{peak_tag}")

    def get_user_input(self) -> Optional[Tuple]:
        """Get and validate user input."""
        try:
            print(f"\n{Colors.BOLD}Enter Ride Details:{Colors.END}")

            # Distance input
            while True:
                distance = input(f"  Distance (km): {Colors.GREEN}")
                print(Colors.END, end='')
                try:
                    distance = float(distance)
                    if distance <= 0:
                        print(f"  {Colors.RED}❌ Distance must be positive{Colors.END}")
                        continue
                    if distance > 500:
                        print(f"  {Colors.YELLOW}⚠️  Long distance! Are you sure? (y/n): {Colors.END}", end='')
                        if input().lower() != 'y':
                            continue
                    break
                except ValueError:
                    print(f"  {Colors.RED}❌ Please enter a valid number{Colors.END}")

            # Vehicle type input
            while True:
                vehicle = input(f"  Vehicle Type: {Colors.GREEN}").strip()
                valid_vehicles = [v.lower() for v in VehicleConfig.list_vehicles()]
                #vehicle = input(f"  Vehicle Type: {Colors.GREEN}").strip().title()
                print(Colors.END, end='')
                if vehicle in VehicleConfig.list_vehicles():
                    break
                print(
                    f"  {Colors.RED}❌ Invalid vehicle type. Choose from: {', '.join(VehicleConfig.list_vehicles())}{Colors.END}")
            # Hour input
            while True:
                hour = input(f"  Hour of Day (0-23): {Colors.GREEN}")
                print(Colors.END, end='')
                try:
                    hour = int(hour)
                    if 0 <= hour <= 23:
                        break
                    print(f"  {Colors.RED}❌ Hour must be between 0 and 23{Colors.END}")
                except ValueError:
                    print(f"  {Colors.RED}❌ Please enter a valid hour{Colors.END}")
            # Promo code input (optional)
            promo = input(f"  Promo Code (press Enter to skip): {Colors.GREEN}").strip().upper()
            print(Colors.END, end='')
            if not promo:
                promo = None
            return distance, vehicle, hour, promo
        except KeyboardInterrupt:
            print(f"\n\n{Colors.YELLOW}Operation cancelled by user{Colors.END}")
            return None
        except Exception as e:
            print(f"\n{Colors.RED}❌ Error: {e}{Colors.END}")
            return None
    def process_ride(self):
        """Process a single ride calculation."""
        # Show vehicle options
        self.display_vehicle_menu()
        # Show promo codes
        self.display_promo_codes()
        # Get input
        user_input = self.get_user_input()
        if not user_input:
            return False
        distance, vehicle, hour, promo = user_input
        # Create ride
        ride = Ride(distance, vehicle, hour, promo)
        # Validate
        if not ride.is_valid:
            print(f"\n{Colors.RED}❌ Service Not Available{Colors.END}")
            print(f"'{vehicle}' is not a valid vehicle type.")
            return False

        # Check promo code
        if promo and not ride.promo_details:
            print(f"\n{Colors.YELLOW}⚠️  Promo code '{promo}' is invalid or cannot be applied to this ride{Colors.END}")
            print(f"Proceeding without promo code...\n")

        # Add to history
        self.history.add_ride(ride)

        # Print receipt
        ReceiptPrinter.print_screen_receipt(ride)

        # Offer to save
        save = input(f"Save receipt to file? (y/n): {Colors.GREEN}").lower()
        print(Colors.END, end='')
        if save == 'y':
            filename = ReceiptPrinter.save_receipt_file(ride)
            if filename:
                print(f"{Colors.GREEN}✓ Receipt saved to: {filename}{Colors.END}")

        return True

    def show_session_summary(self):
        """Display session analytics."""
        analytics = self.history.get_analytics()

        if not analytics:
            return

        print("\n" + "=" * 60)
        print("SESSION SUMMARY".center(60))
        print("=" * 60)

        print(f"  Total Rides:         {analytics['total_rides']}")
        print(f"  Total Distance:      {analytics['total_distance']:.2f} km")
        print(f"  Total Amount:        ₹{analytics['total_amount']:.2f}")
        if analytics['total_savings'] > 0:
            print(f"  {Colors.GREEN}Total Savings:       ₹{analytics['total_savings']:.2f}{Colors.END}")
        print(f"  Average Fare:        ₹{analytics['average_fare']:.2f}")

        # Offer to save history
        save = input(f"\nSave ride history? (y/n): {Colors.GREEN}").lower()
        print(Colors.END, end='')
        if save == 'y':
            if self.history.save_to_file():
                print(f"{Colors.GREEN}✓ History saved to: {self.history.filename}{Colors.END}")

    def run(self):
        """Main application loop."""
        self.print_header()

        print(f"{Colors.BOLD}Welcome to CityCab Fare Calculator!{Colors.END}")
        print(f"Calculate fares with dynamic pricing, promo codes, and more.\n")

        while self.session_active:
            # Process ride
            self.process_ride()

            # Ask for another calculation
            print(f"\n{Colors.BOLD}Calculate another ride? (y/n): {Colors.END}", end='')
            choice = input().lower()

            if choice != 'y':
                self.session_active = False

        # Show summary
        self.show_session_summary()

        print(f"\n{Colors.BOLD}{Colors.GREEN}Thank you for using CityCab! Safe travels! 🚖{Colors.END}\n")


def main():
    """Application entry point."""
    try:
        app = FareCalcApp()
        app.run()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Application terminated by user{Colors.END}")
    except Exception as e:
        print(f"\n{Colors.RED}Fatal Error: {e}{Colors.END}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()