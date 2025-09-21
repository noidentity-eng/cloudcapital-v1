"""AWS Athena client for CUR (Cost and Usage Report) queries."""

import boto3
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import structlog
from ..config import settings
from ..core.timeutils import month_bounds_utc, yesterday_window, last_30d_before

logger = structlog.get_logger()


class AthenaClient:
    """AWS Athena client for CUR queries."""
    
    def __init__(self, session: Optional[boto3.Session] = None):
        """Initialize Athena client.
        
        Args:
            session: Optional boto3 session (for cross-account access)
        """
        if session:
            self.athena_client = session.client('athena', region_name=settings.AWS_REGION)
        else:
            self.athena_client = boto3.client('athena', region_name=settings.AWS_REGION)
        
        self.database = settings.ATHENA_DATABASE
        self.table = settings.ATHENA_TABLE
        self.workgroup = settings.ATHENA_WORKGROUP
        self.output_s3_uri = settings.ATHENA_OUTPUT_S3_URI
        self.payer_account_id = settings.CUR_PAYER_ACCOUNT_ID
    
    def run_query(self, sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Run a SQL query and return results as list of dictionaries.
        
        Args:
            sql: SQL query string
            params: Optional parameters for the query
            
        Returns:
            List of dictionaries representing query results
        """
        try:
            # Start query execution
            response = self.athena_client.start_query_execution(
                QueryString=sql,
                QueryExecutionContext={'Database': self.database},
                ResultConfiguration={'OutputLocation': self.output_s3_uri},
                WorkGroup=self.workgroup
            )
            
            query_execution_id = response['QueryExecutionId']
            logger.info("Athena query started", query_id=query_execution_id)
            
            # Poll for completion
            while True:
                response = self.athena_client.get_query_execution(
                    QueryExecutionId=query_execution_id
                )
                
                status = response['QueryExecution']['Status']['State']
                
                if status == 'SUCCEEDED':
                    break
                elif status in ['FAILED', 'CANCELLED']:
                    reason = response['QueryExecution']['Status'].get('StateChangeReason', 'Unknown error')
                    logger.error("Athena query failed", query_id=query_execution_id, reason=reason)
                    raise Exception(f"Athena query failed: {reason}")
                
                time.sleep(2)  # Wait 2 seconds before checking again
            
            # Get results
            results = []
            next_token = None
            
            while True:
                if next_token:
                    response = self.athena_client.get_query_results(
                        QueryExecutionId=query_execution_id,
                        NextToken=next_token
                    )
                else:
                    response = self.athena_client.get_query_results(
                        QueryExecutionId=query_execution_id
                    )
                
                # Skip header row
                rows = response['ResultSet']['Rows'][1:] if len(response['ResultSet']['Rows']) > 1 else []
                
                for row in rows:
                    result_dict = {}
                    for i, data in enumerate(row['Data']):
                        column_name = response['ResultSet']['ResultSetMetadata']['ColumnInfo'][i]['Name']
                        result_dict[column_name] = data.get('VarCharValue', '')
                    results.append(result_dict)
                
                next_token = response.get('NextToken')
                if not next_token:
                    break
            
            logger.info("Athena query completed", query_id=query_execution_id, result_count=len(results))
            return results
            
        except Exception as e:
            logger.error("Athena query error", error=str(e), sql=sql[:200])
            raise
    
    def _get_payer_clause(self) -> str:
        """Get payer account filter clause if configured."""
        if self.payer_account_id:
            return f"AND bill_payer_account_id = '{self.payer_account_id}'"
        return ""
    
    def _get_effective_cost_expr(self) -> str:
        """Get effective cost expression for CUR queries."""
        return "COALESCE(savings_plan_savings_plan_effective_cost, reservation_effective_cost, line_item_unblended_cost)"
    
    def sql_top_services_mtd(self, limit: int = 3) -> str:
        """Build SQL for top services MTD query."""
        first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
        payer_clause = self._get_payer_clause()
        effective_cost = self._get_effective_cost_expr()
        
        sql = f"""
        SELECT product_product_name AS service,
               SUM({effective_cost}) AS amount
        FROM   {self.table}
        WHERE  line_item_usage_start_date >= TIMESTAMP '{first_of_month.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_usage_start_date <  TIMESTAMP '{today_utc.strftime('%Y-%m-%d %H:%M:%S')}'
          {payer_clause}
        GROUP BY 1
        ORDER BY amount DESC
        LIMIT {limit}
        """
        return sql.strip()
    
    def sql_accounts_mtd(self) -> str:
        """Build SQL for accounts MTD query."""
        first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
        payer_clause = self._get_payer_clause()
        effective_cost = self._get_effective_cost_expr()
        
        sql = f"""
        SELECT line_item_usage_account_id AS account_id,
               SUM({effective_cost}) AS amount
        FROM   {self.table}
        WHERE  line_item_usage_start_date >= TIMESTAMP '{first_of_month.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_usage_start_date <  TIMESTAMP '{today_utc.strftime('%Y-%m-%d %H:%M:%S')}'
          {payer_clause}
        GROUP BY 1
        ORDER BY amount DESC
        """
        return sql.strip()
    
    def sql_credits_mtd(self) -> str:
        """Build SQL for credits MTD query."""
        first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
        payer_clause = self._get_payer_clause()
        
        sql = f"""
        SELECT SUM(-1 * line_item_unblended_cost) AS credits_amount
        FROM   {self.table}
        WHERE  line_item_usage_start_date >= TIMESTAMP '{first_of_month.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_usage_start_date <  TIMESTAMP '{today_utc.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_line_item_type = 'Credit'
          {payer_clause}
        """
        return sql.strip()
    
    def sql_yesterday_data_transfer(self) -> str:
        """Build SQL for yesterday data transfer hotspots query."""
        yesterday_start, yesterday_end = yesterday_window(datetime.utcnow())
        payer_clause = self._get_payer_clause()
        effective_cost = self._get_effective_cost_expr()
        
        sql = f"""
        SELECT product_product_name AS service,
               line_item_usage_type AS usage_type,
               SUM({effective_cost}) AS amount
        FROM   {self.table}
        WHERE  line_item_usage_start_date >= TIMESTAMP '{yesterday_start.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_usage_start_date <  TIMESTAMP '{yesterday_end.strftime('%Y-%m-%d %H:%M:%S')}'
          AND  line_item_usage_type LIKE 'DataTransfer%%'
          {payer_clause}
        GROUP BY 1,2
        ORDER BY amount DESC
        LIMIT 20
        """
        return sql.strip()
    
    def sql_first_time_charges_yday_vs_30d(self) -> str:
        """Build SQL for first-time charges query."""
        yesterday_start, yesterday_end = yesterday_window(datetime.utcnow())
        last_30d_start, last_30d_end = last_30d_before(datetime.utcnow())
        payer_clause = self._get_payer_clause()
        effective_cost = self._get_effective_cost_expr()
        
        sql = f"""
        WITH yday AS (
          SELECT DISTINCT product_product_name AS svc
          FROM {self.table}
          WHERE line_item_usage_start_date >= TIMESTAMP '{yesterday_start.strftime('%Y-%m-%d %H:%M:%S')}'
            AND line_item_usage_start_date <  TIMESTAMP '{yesterday_end.strftime('%Y-%m-%d %H:%M:%S')}'
            {payer_clause}
            AND {effective_cost} > 0.0
        ), last30 AS (
          SELECT DISTINCT product_product_name AS svc
          FROM {self.table}
          WHERE line_item_usage_start_date >= TIMESTAMP '{last_30d_start.strftime('%Y-%m-%d %H:%M:%S')}'
            AND line_item_usage_start_date <  TIMESTAMP '{yesterday_start.strftime('%Y-%m-%d %H:%M:%S')}'
            {payer_clause}
        )
        SELECT yday.svc
        FROM yday LEFT JOIN last30 USING (svc)
        WHERE last30.svc IS NULL
        """
        return sql.strip()
    
    def get_top_services_mtd(self, limit: int = 3) -> List[Dict[str, Any]]:
        """Get top services for current month from CUR."""
        try:
            sql = self.sql_top_services_mtd(limit)
            results = self.run_query(sql)
            
            services = []
            for row in results:
                services.append({
                    'service': row.get('service', 'Unknown'),
                    'amount': float(row.get('amount', 0))
                })
            
            logger.info("Top services from CUR retrieved", count=len(services))
            return services
            
        except Exception as e:
            logger.error("Failed to get top services from CUR", error=str(e))
            return []
    
    def get_accounts_mtd(self) -> List[Dict[str, Any]]:
        """Get account breakdown for current month from CUR."""
        try:
            sql = self.sql_accounts_mtd()
            results = self.run_query(sql)
            
            accounts = []
            for row in results:
                accounts.append({
                    'account_id': row.get('account_id', 'Unknown'),
                    'amount': float(row.get('amount', 0))
                })
            
            logger.info("Account breakdown from CUR retrieved", count=len(accounts))
            return accounts
            
        except Exception as e:
            logger.error("Failed to get account breakdown from CUR", error=str(e))
            return []
    
    def get_credits_mtd(self) -> Dict[str, Any]:
        """Get credits for current month from CUR."""
        try:
            sql = self.sql_credits_mtd()
            results = self.run_query(sql)
            
            credits_amount = 0.0
            if results and len(results) > 0:
                credits_amount = float(results[0].get('credits_amount', 0))
            
            logger.info("Credits from CUR retrieved", amount=credits_amount)
            return {
                'remaining_credits': credits_amount,
                'nearest_expiry': None  # Would need additional query for expiry dates
            }
            
        except Exception as e:
            logger.error("Failed to get credits from CUR", error=str(e))
            return {'remaining_credits': 0.0, 'nearest_expiry': None}
    
    def get_yesterday_data_transfer(self) -> List[Dict[str, Any]]:
        """Get data transfer costs for yesterday from CUR."""
        try:
            sql = self.sql_yesterday_data_transfer()
            results = self.run_query(sql)
            
            data_transfer_items = []
            for row in results:
                data_transfer_items.append({
                    'usage_type': row.get('usage_type', 'Unknown'),
                    'cost': float(row.get('amount', 0))
                })
            
            logger.info("Data transfer costs from CUR retrieved", count=len(data_transfer_items))
            return data_transfer_items
            
        except Exception as e:
            logger.error("Failed to get data transfer costs from CUR", error=str(e))
            return []
    
    def get_first_time_charges_yday_vs_30d(self) -> List[str]:
        """Get first-time charges from CUR."""
        try:
            sql = self.sql_first_time_charges_yday_vs_30d()
            results = self.run_query(sql)
            
            services = []
            for row in results:
                service = row.get('svc', '')
                if service:
                    services.append(service)
            
            logger.info("First-time charges from CUR retrieved", count=len(services))
            return services
            
        except Exception as e:
            logger.error("Failed to get first-time charges from CUR", error=str(e))
            return []
    
    def max_usage_ts(self, rows: List[Dict[str, Any]], col: str = "line_item_usage_start_date") -> Optional[str]:
        """Get the maximum usage timestamp from query results.
        
        Args:
            rows: List of dictionaries from query results
            col: Column name to find max timestamp from
            
        Returns:
            ISO8601 timestamp string or None if no valid timestamps found
        """
        try:
            if not rows:
                return None
            
            # Find the latest timestamp
            latest = None
            for row in rows:
                if row.get(col):
                    timestamp_str = str(row[col])
                    # Normalize to ISO format if needed
                    if "T" not in timestamp_str:
                        timestamp_str = f"{timestamp_str}T00:00:00Z"
                    elif not timestamp_str.endswith("Z") and "+00:00" not in timestamp_str:
                        timestamp_str = timestamp_str.replace(" ", "T") + "Z"
                    
                    if latest is None or timestamp_str > latest:
                        latest = timestamp_str
            
            return latest
            
        except Exception as e:
            logger.error("Failed to get max usage timestamp", error=str(e))
            return None
