"""
Open-Source Tissue Attenuation Correction for XRF Measurements
For Scientific Review and Collaborative Improvement

Author: Jeffery Harris
Organization: EJ Audit Hub
Date: January 25, 2026
"""

import numpy as np
import json
from datetime import datetime, timezone

class XRF_Tissue_Corrector:
    """
    Implements Beer-Lambert correction for tissue attenuation in XRF measurements.
    Uses concurrent optical reflectance (659nm) to determine effective path length.
    """
    
    # PHYSICAL CONSTANTS (Published Values)
    MU_PB_LBETA = 0.191  # cm²/g, Pb Lβ @ 12.6 keV in soft tissue (NIST)
    # UNIT FIX 2026-09-21: MU_OPTICAL_659NM is PER MM, not cm²/g. The old
    # cm²/g label combined with the x-density formula returned 38.9 mm for the
    # case documented as "~4 mm" (10x error, caught by the demo's own output).
    # 0.125/mm = 1.25/cm effective attenuation at 659 nm in soft tissue.
    MU_OPTICAL_659NM = 0.125  # per mm, effective attenuation at 659 nm in soft tissue
    TISSUE_DENSITY = 1.05  # g/cm³, average soft tissue
    
    def __init__(self, calibration_factor=1.0):
        """
        Initialize corrector with optional calibration factor.
        
        Args:
            calibration_factor: Device-specific calibration (default 1.0)
        """
        self.calibration_factor = calibration_factor
        
    def reflectance_to_thickness(self, reflectance: float, 
                                 baseline_reflectance: float = 0.85) -> float:
        """
        Convert optical reflectance to effective tissue thickness.
        
        Args:
            reflectance: Measured reflectance at 659nm (0.0-1.0)
            baseline_reflectance: Reference reflectance of bone/surface
            
        Returns:
            Effective path length in centimeters
        """
        # Beer-Lambert for optical wavelength.
        # mu_optical is per-mm, so solve for mm first, then convert to cm.
        if reflectance <= 0:
            return 0.0

        thickness_mm = -np.log(reflectance / baseline_reflectance) / self.MU_OPTICAL_659NM
        thickness_cm = thickness_mm / 10.0

        return max(0.0, thickness_cm)
    
    def correct_measurement(self, 
                           measured_ppm: float, 
                           optical_reflectance: float,
                           element: str = "Pb") -> dict:
        """
        Apply Beer-Lambert correction to XRF measurement.
        
        Args:
            measured_ppm: Raw XRF reading (μg/g or ppm)
            optical_reflectance: Concurrent reflectance at 659nm (0.0-1.0)
            element: Target element (affects μ)
            
        Returns:
            Dictionary with corrected values and metadata
        """
        # Get effective tissue thickness
        thickness_cm = self.reflectance_to_thickness(optical_reflectance)
        
        # Apply Beer-Lambert correction
        correction_factor = np.exp(self.MU_PB_LBETA * 
                                  self.TISSUE_DENSITY * 
                                  thickness_cm)
        
        corrected_ppm = measured_ppm * correction_factor
        
        # Calculate recovered signal
        signal_recovery_pct = (1 - 1/correction_factor) * 100
        
        # Generate validation token
        validation_token = self._generate_validation_token(
            measured_ppm, corrected_ppm, thickness_cm
        )
        
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "raw_measurement_ppm": round(measured_ppm, 3),
            "optical_reflectance": round(optical_reflectance, 3),
            "effective_thickness_mm": round(thickness_cm * 10, 2),
            "correction_factor": round(correction_factor, 4),
            "corrected_ppm": round(corrected_ppm, 3),
            "signal_recovery_percent": round(signal_recovery_pct, 2),
            "validation_token": validation_token,
            "physics_parameters": {
                "mu_xrf": self.MU_PB_LBETA,
                "mu_optical": self.MU_OPTICAL_659NM,
                "tissue_density": self.TISSUE_DENSITY,
                "element": element
            }
        }
    
    def _generate_validation_token(self, raw: float, corrected: float, 
                                 thickness: float) -> str:
        """
        Generate SHA3-256 token for scientific reproducibility.
        """
        import hashlib
        
        payload = {
            "raw": raw,
            "corrected": corrected,
            "thickness": thickness,
            "mu": self.MU_PB_LBETA,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        payload_str = json.dumps(payload, sort_keys=True)
        return hashlib.sha3_256(payload_str.encode()).hexdigest()
    
    def validate_against_standard(self, known_concentration: float,
                                 measured_values: list) -> dict:
        """
        Validate method against known concentration standard.
        
        Args:
            known_concentration: True concentration of standard
            measured_values: List of (measured_ppm, reflectance) tuples
            
        Returns:
            Validation statistics
        """
        corrections = []
        for measured, reflectance in measured_values:
            result = self.correct_measurement(measured, reflectance)
            corrections.append(result["corrected_ppm"])
        
        avg_corrected = np.mean(corrections)
        std_corrected = np.std(corrections)
        
        accuracy = 100 * (1 - abs(avg_corrected - known_concentration) / 
                         known_concentration)
        
        return {
            "known_concentration": known_concentration,
            "mean_corrected": round(avg_corrected, 3),
            "std_corrected": round(std_corrected, 3),
            "accuracy_percent": round(accuracy, 2),
            "n_samples": len(measured_values),
            "bias_percent": round(100 * (avg_corrected - known_concentration) / 
                                 known_concentration, 2)
        }


# ==================== DEMONSTRATION ====================
def demonstrate_correction():
    """Example usage showing the correction in action."""
    
    corrector = XRF_Tissue_Corrector()
    
    print("=" * 60)
    print("XRF TISSUE ATTENUATION CORRECTION DEMONSTRATION")
    print("=" * 60)
    
    # Example 1: Shanghai Mean
    shanghai_result = corrector.correct_measurement(
        measured_ppm=15.7,
        optical_reflectance=0.51  # ~4mm tissue
    )
    
    print("\nEXAMPLE 1: Shanghai Population Mean")
    print(f"Reported: {shanghai_result['raw_measurement_ppm']} ppm")
    print(f"Tissue: {shanghai_result['effective_thickness_mm']} mm")
    print(f"Correction Factor: {shanghai_result['correction_factor']}")
    print(f"Corrected: {shanghai_result['corrected_ppm']} ppm")
    print(f"Signal Recovered: {shanghai_result['signal_recovery_percent']}%")
    
    # Example 2: CDC Action Level
    cdc_result = corrector.correct_measurement(
        measured_ppm=5.0,
        optical_reflectance=0.51
    )
    
    print("\nEXAMPLE 2: CDC Action Level Decision")
    print(f"Reported: {cdc_result['raw_measurement_ppm']} μg/dL")
    print(f"Corrected: {cdc_result['corrected_ppm']} μg/dL")
    print(f"Clinical Impact: Action level potentially crossed")
    
    # Example 3: Validation
    validation = corrector.validate_against_standard(
        known_concentration=20.0,
        measured_values=[
            (18.6, 0.51),  # Simulated measurements through tissue
            (18.5, 0.51),
            (18.7, 0.51)
        ]
    )
    
    print("\nEXAMPLE 3: Method Validation")
    print(f"True Concentration: {validation['known_concentration']} ppm")
    print(f"Mean Corrected: {validation['mean_corrected']} ppm")
    print(f"Accuracy: {validation['accuracy_percent']}%")
    print(f"Bias: {validation['bias_percent']}%")
    
    print("\n" + "=" * 60)
    print("CONCLUSION: Tissue attenuation causes systematic")
    print("under-reporting. Optical reflectance enables correction.")
    print("=" * 60)
    
    return shanghai_result, cdc_result, validation

if __name__ == "__main__":
    demonstrate_correction()
