"""Hotspot detection heuristics for cost anomalies."""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import structlog

logger = structlog.get_logger()


class HotspotDetector:
    """Detect cost hotspots using heuristic rules."""
    
    def __init__(self):
        self.rules = [
            self._check_data_transfer_spike,
            self._check_ebs_iops_spike,
            self._check_cloudwatch_spike
        ]
    
    def detect_hotspot(self, 
                      current_data: Dict[str, Any], 
                      historical_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Detect cost hotspot using heuristic rules.
        
        Args:
            current_data: Current period cost data
            historical_data: Historical period cost data for comparison
            
        Returns:
            Hotspot information or None if no hotspot detected
        """
        try:
            # Apply rules in order, return first match
            for rule in self.rules:
                hotspot = rule(current_data, historical_data)
                if hotspot:
                    logger.info("Hotspot detected", 
                               rule=rule.__name__,
                               hotspot=hotspot)
                    return hotspot
            
            logger.debug("No hotspot detected")
            return None
            
        except Exception as e:
            logger.error("Hotspot detection failed", error=str(e))
            return None
    
    def _check_data_transfer_spike(self, 
                                  current: Dict[str, Any], 
                                  historical: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Check for Data Transfer cost spike (WoW >50% & >$100)."""
        try:
            # Get current and historical data transfer costs
            current_dt_cost = self._get_data_transfer_cost(current)
            historical_dt_cost = self._get_data_transfer_cost(historical)
            
            if current_dt_cost <= 0 or historical_dt_cost <= 0:
                return None
            
            # Calculate week-over-week change
            wow_delta_pct = ((current_dt_cost - historical_dt_cost) / historical_dt_cost) * 100
            wow_delta_abs = current_dt_cost - historical_dt_cost
            
            # Check thresholds: >50% increase AND >$100 absolute increase
            if wow_delta_pct > 50 and wow_delta_abs > 100:
                return {
                    'label': f'Data Transfer costs increased by ${wow_delta_abs:.2f} ({wow_delta_pct:.1f}%)',
                    'delta_abs': wow_delta_abs,
                    'delta_pct': wow_delta_pct,
                    'window': 'WoW',
                    'type': 'data_transfer',
                    'current_cost': current_dt_cost,
                    'historical_cost': historical_dt_cost
                }
            
            return None
            
        except Exception as e:
            logger.error("Data transfer spike check failed", error=str(e))
            return None
    
    def _check_ebs_iops_spike(self, 
                             current: Dict[str, Any], 
                             historical: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Check for EBS IOPS/Throughput add-on spike (>$150 & >30%)."""
        try:
            # Get EBS IOPS and throughput costs
            current_ebs_cost = self._get_ebs_iops_cost(current)
            historical_ebs_cost = self._get_ebs_iops_cost(historical)
            
            if current_ebs_cost <= 0 or historical_ebs_cost <= 0:
                return None
            
            # Calculate change
            delta_pct = ((current_ebs_cost - historical_ebs_cost) / historical_ebs_cost) * 100
            delta_abs = current_ebs_cost - historical_ebs_cost
            
            # Check thresholds: >$150 absolute increase AND >30% increase
            if delta_abs > 150 and delta_pct > 30:
                return {
                    'label': f'EBS IOPS/Throughput costs increased by ${delta_abs:.2f} ({delta_pct:.1f}%)',
                    'delta_abs': delta_abs,
                    'delta_pct': delta_pct,
                    'window': 'WoW',
                    'type': 'ebs_iops',
                    'current_cost': current_ebs_cost,
                    'historical_cost': historical_ebs_cost
                }
            
            return None
            
        except Exception as e:
            logger.error("EBS IOPS spike check failed", error=str(e))
            return None
    
    def _check_cloudwatch_spike(self, 
                               current: Dict[str, Any], 
                               historical: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Check for CloudWatch logs/metrics spike (>50% & >$50)."""
        try:
            # Get CloudWatch costs
            current_cw_cost = self._get_cloudwatch_cost(current)
            historical_cw_cost = self._get_cloudwatch_cost(historical)
            
            if current_cw_cost <= 0 or historical_cw_cost <= 0:
                return None
            
            # Calculate change
            delta_pct = ((current_cw_cost - historical_cw_cost) / historical_cw_cost) * 100
            delta_abs = current_cw_cost - historical_cw_cost
            
            # Check thresholds: >50% increase AND >$50 absolute increase
            if delta_pct > 50 and delta_abs > 50:
                return {
                    'label': f'CloudWatch logs/metrics costs increased by ${delta_abs:.2f} ({delta_pct:.1f}%)',
                    'delta_abs': delta_abs,
                    'delta_pct': delta_pct,
                    'window': 'WoW',
                    'type': 'cloudwatch',
                    'current_cost': current_cw_cost,
                    'historical_cost': historical_cw_cost
                }
            
            return None
            
        except Exception as e:
            logger.error("CloudWatch spike check failed", error=str(e))
            return None
    
    def _get_data_transfer_cost(self, data: Dict[str, Any]) -> float:
        """Extract Data Transfer cost from cost data."""
        try:
            # Look for Data Transfer usage types
            data_transfer_usage_types = [
                'DataTransfer-Out-Bytes',
                'DataTransfer-In-Bytes',
                'DataTransfer-Out-Internet',
                'DataTransfer-In-Internet',
                'DataTransfer-Regional-Bytes'
            ]
            
            total_cost = 0.0
            for usage_type in data_transfer_usage_types:
                cost = data.get('usage_types', {}).get(usage_type, 0)
                total_cost += float(cost)
            
            return total_cost
            
        except Exception as e:
            logger.error("Failed to extract data transfer cost", error=str(e))
            return 0.0
    
    def _get_ebs_iops_cost(self, data: Dict[str, Any]) -> float:
        """Extract EBS IOPS and throughput cost from cost data."""
        try:
            # Look for EBS IOPS and throughput usage types
            ebs_usage_types = [
                'EBS:VolumeIOUsage',
                'EBS:VolumeP-IOPS.piops',
                'EBS:VolumeP-Throughput.tp',
                'EBS:VolumeUsage.gp3'
            ]
            
            total_cost = 0.0
            for usage_type in ebs_usage_types:
                cost = data.get('usage_types', {}).get(usage_type, 0)
                total_cost += float(cost)
            
            return total_cost
            
        except Exception as e:
            logger.error("Failed to extract EBS IOPS cost", error=str(e))
            return 0.0
    
    def _get_cloudwatch_cost(self, data: Dict[str, Any]) -> float:
        """Extract CloudWatch logs and metrics cost from cost data."""
        try:
            # Look for CloudWatch usage types
            cw_usage_types = [
                'CloudWatch-LogStorage',
                'CloudWatch-LogDataIngestion',
                'CloudWatch-MetricStorage',
                'CloudWatch-APIRequests'
            ]
            
            total_cost = 0.0
            for usage_type in cw_usage_types:
                cost = data.get('usage_types', {}).get(usage_type, 0)
                total_cost += float(cost)
            
            return total_cost
            
        except Exception as e:
            logger.error("Failed to extract CloudWatch cost", error=str(e))
            return 0.0


class CostDataProcessor:
    """Process cost data for hotspot detection."""
    
    def __init__(self):
        self.hotspot_detector = HotspotDetector()
    
    def process_cost_data(self, 
                         current_period_data: List[Dict[str, Any]], 
                         historical_period_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process cost data for hotspot detection.
        
        Args:
            current_period_data: Current period cost data
            historical_period_data: Historical period cost data
            
        Returns:
            Processed cost data with usage type breakdowns
        """
        try:
            # Aggregate current period data
            current_aggregated = self._aggregate_cost_data(current_period_data)
            
            # Aggregate historical period data
            historical_aggregated = self._aggregate_cost_data(historical_period_data)
            
            # Detect hotspot
            hotspot = self.hotspot_detector.detect_hotspot(
                current_aggregated, historical_aggregated
            )
            
            return {
                'current_period': current_aggregated,
                'historical_period': historical_aggregated,
                'hotspot': hotspot
            }
            
        except Exception as e:
            logger.error("Cost data processing failed", error=str(e))
            return {
                'current_period': {},
                'historical_period': {},
                'hotspot': None
            }
    
    def _aggregate_cost_data(self, cost_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregate cost data by usage type."""
        try:
            aggregated = {
                'total_cost': 0.0,
                'usage_types': {},
                'services': {}
            }
            
            for data_point in cost_data:
                # Extract cost and usage type
                cost = float(data_point.get('cost', 0))
                usage_type = data_point.get('usage_type', 'Unknown')
                service = data_point.get('service', 'Unknown')
                
                # Aggregate by usage type
                if usage_type not in aggregated['usage_types']:
                    aggregated['usage_types'][usage_type] = 0.0
                aggregated['usage_types'][usage_type] += cost
                
                # Aggregate by service
                if service not in aggregated['services']:
                    aggregated['services'][service] = 0.0
                aggregated['services'][service] += cost
                
                # Total cost
                aggregated['total_cost'] += cost
            
            return aggregated
            
        except Exception as e:
            logger.error("Cost data aggregation failed", error=str(e))
            return {
                'total_cost': 0.0,
                'usage_types': {},
                'services': {}
            }


# Global instance
hotspot_detector = HotspotDetector()
cost_data_processor = CostDataProcessor()
