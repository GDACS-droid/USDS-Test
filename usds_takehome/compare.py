"""
Comparison module for claims comparison tool.

Core logic for comparing legacy vs new system data and identifying discrepancies.
"""

import duckdb
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
import json

from .config import Config, get_config
from .normalize import DataNormalizer, create_normalizer

logger = logging.getLogger(__name__)


@dataclass
class ComparisonResult:
    """Container for comparison results."""
    table_pair: str
    legacy_table: str
    newsys_table: str
    
    # Row-level metrics
    legacy_row_count: int = 0
    newsys_row_count: int = 0
    row_count_diff: int = 0
    row_count_diff_pct: float = 0.0
    
    # Key coverage
    keys_only_in_legacy: int = 0
    keys_only_in_newsys: int = 0
    keys_in_both: int = 0
    duplicate_keys_legacy: int = 0
    duplicate_keys_newsys: int = 0
    
    # Field-level mismatches
    field_mismatch_counts: Dict[str, int] = field(default_factory=dict)
    field_mismatch_rates: Dict[str, float] = field(default_factory=dict)
    
    # Payment deltas (for claims)
    total_payment_legacy: float = 0.0
    total_payment_newsys: float = 0.0
    total_payment_delta: float = 0.0
    payment_delta_distribution: Dict[str, int] = field(default_factory=dict)
    
    # Top differences
    top_diffs: List[Dict[str, Any]] = field(default_factory=list)
    
    # Trends
    trends_by_year: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    trends_by_provider: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    # Type issues
    type_mismatches: List[Dict[str, Any]] = field(default_factory=list)
    
    # Errors
    errors: List[str] = field(default_factory=list)


class DataComparator:
    """Performs comparisons between legacy and new system data."""
    
    def __init__(self, conn: duckdb.DuckDBPyConnection, config: Config):
        """
        Initialize the comparator.
        
        Args:
            conn: Active DuckDB connection
            config: Configuration object
        """
        self.conn = conn
        self.config = config
        self.normalizer = create_normalizer(conn, config)
        self.results: List[ComparisonResult] = []
    
    def compare_beneficiary_tables(self, year: str) -> ComparisonResult:
        """
        Compare beneficiary summary tables for a given year.
        
        Args:
            year: Year to compare (e.g., "2008")
            
        Returns:
            ComparisonResult with comparison metrics
        """
        legacy_table = f"beneficiary_legacy_{year}"
        newsys_table = f"beneficiary_newsys_{year}"
        
        result = ComparisonResult(
            table_pair=f"beneficiary_{year}",
            legacy_table=legacy_table,
            newsys_table=newsys_table
        )
        
        try:
            # Check tables exist
            if not self._table_exists(legacy_table) or not self._table_exists(newsys_table):
                result.errors.append(f"One or both tables missing: {legacy_table}, {newsys_table}")
                return result
            
            # Row counts
            result.legacy_row_count = self._get_row_count(legacy_table)
            result.newsys_row_count = self._get_row_count(newsys_table)
            result.row_count_diff = result.newsys_row_count - result.legacy_row_count
            if result.legacy_row_count > 0:
                result.row_count_diff_pct = (result.row_count_diff / result.legacy_row_count) * 100
            
            # Key analysis
            key_col = self.config.columns.beneficiary_key[0]
            result.keys_only_in_legacy, result.keys_only_in_newsys, result.keys_in_both = \
                self._analyze_key_coverage(legacy_table, newsys_table, key_col)
            
            result.duplicate_keys_legacy = self._count_duplicate_keys(legacy_table, key_col)
            result.duplicate_keys_newsys = self._count_duplicate_keys(newsys_table, key_col)
            
            # Field-level comparison
            result.field_mismatch_counts, result.field_mismatch_rates = \
                self._compare_fields(legacy_table, newsys_table, key_col)
            
            # Type mismatches
            result.type_mismatches = self.normalizer.detect_type_mismatches(
                legacy_table, newsys_table
            )
            
            # Top differences (by total payment difference)
            result.top_diffs = self._find_top_beneficiary_diffs(
                legacy_table, newsys_table, key_col
            )
            
            logger.info(f"Completed beneficiary comparison for {year}")
            
        except Exception as e:
            error_msg = f"Error comparing beneficiary tables for {year}: {e}"
            logger.error(error_msg)
            result.errors.append(error_msg)
        
        self.results.append(result)
        return result
    
    def compare_carrier_tables(self, sample: str) -> ComparisonResult:
        """
        Compare carrier claims tables for a given sample.
        
        Args:
            sample: Sample identifier (e.g., "1A")
            
        Returns:
            ComparisonResult with comparison metrics
        """
        sample_lower = sample.lower()
        legacy_table = f"carrier_legacy_{sample_lower}"
        newsys_table = f"carrier_newsys_{sample_lower}"
        
        result = ComparisonResult(
            table_pair=f"carrier_{sample}",
            legacy_table=legacy_table,
            newsys_table=newsys_table
        )
        
        try:
            # Check tables exist
            if not self._table_exists(legacy_table) or not self._table_exists(newsys_table):
                result.errors.append(f"One or both tables missing: {legacy_table}, {newsys_table}")
                return result
            
            # Row counts
            result.legacy_row_count = self._get_row_count(legacy_table)
            result.newsys_row_count = self._get_row_count(newsys_table)
            result.row_count_diff = result.newsys_row_count - result.legacy_row_count
            if result.legacy_row_count > 0:
                result.row_count_diff_pct = (result.row_count_diff / result.legacy_row_count) * 100
            
            # Key analysis (CLM_ID)
            key_col = self.config.columns.carrier_key[0]
            result.keys_only_in_legacy, result.keys_only_in_newsys, result.keys_in_both = \
                self._analyze_key_coverage(legacy_table, newsys_table, key_col)
            
            result.duplicate_keys_legacy = self._count_duplicate_keys(legacy_table, key_col)
            result.duplicate_keys_newsys = self._count_duplicate_keys(newsys_table, key_col)
            
            # Type mismatches
            result.type_mismatches = self.normalizer.detect_type_mismatches(
                legacy_table, newsys_table
            )
            
            # Payment analysis
            result.total_payment_legacy, result.total_payment_newsys, \
            result.total_payment_delta, result.payment_delta_distribution = \
                self._analyze_payments(legacy_table, newsys_table, key_col)
            
            # Top differences by payment delta
            result.top_diffs = self._find_top_payment_diffs(
                legacy_table, newsys_table, key_col
            )
            
            # Trend analysis by year
            result.trends_by_year = self._analyze_trends_by_year(
                legacy_table, newsys_table, key_col
            )
            
            # Field-level comparison (for matching claims)
            result.field_mismatch_counts, result.field_mismatch_rates = \
                self._compare_carrier_fields(legacy_table, newsys_table, key_col)
            
            logger.info(f"Completed carrier comparison for sample {sample}")
            
        except Exception as e:
            error_msg = f"Error comparing carrier tables for {sample}: {e}"
            logger.error(error_msg)
            result.errors.append(error_msg)
        
        self.results.append(result)
        return result
    
    def _table_exists(self, table_name: str) -> bool:
        """Check if a table exists in the database."""
        try:
            self.conn.execute(f"SELECT 1 FROM {table_name} LIMIT 1")
            return True
        except:
            return False
    
    def _get_row_count(self, table_name: str) -> int:
        """Get row count for a table."""
        result = self.conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
        return result[0] if result else 0
    
    def _analyze_key_coverage(self, table1: str, table2: str, key_col: str) -> Tuple[int, int, int]:
        """
        Analyze key coverage between two tables.
        
        Returns:
            Tuple of (only_in_t1, only_in_t2, in_both)
        """
        # Keys only in legacy
        only_in_t1 = self.conn.execute(f"""
            SELECT COUNT(DISTINCT CAST(l.{key_col} AS VARCHAR))
            FROM {table1} l
            LEFT JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
            WHERE n.{key_col} IS NULL
        """).fetchone()[0]
        
        # Keys only in newsys
        only_in_t2 = self.conn.execute(f"""
            SELECT COUNT(DISTINCT CAST(n.{key_col} AS VARCHAR))
            FROM {table2} n
            LEFT JOIN {table1} l ON CAST(n.{key_col} AS VARCHAR) = CAST(l.{key_col} AS VARCHAR)
            WHERE l.{key_col} IS NULL
        """).fetchone()[0]
        
        # Keys in both
        in_both = self.conn.execute(f"""
            SELECT COUNT(DISTINCT CAST(l.{key_col} AS VARCHAR))
            FROM {table1} l
            INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
        """).fetchone()[0]
        
        return only_in_t1, only_in_t2, in_both
    
    def _count_duplicate_keys(self, table_name: str, key_col: str) -> int:
        """Count records with duplicate keys."""
        result = self.conn.execute(f"""
            SELECT COUNT(*) - COUNT(DISTINCT {key_col})
            FROM {table_name}
        """).fetchone()
        return result[0] if result else 0
    
    def _compare_fields(self, table1: str, table2: str, key_col: str) -> Tuple[Dict[str, int], Dict[str, float]]:
        """
        Compare field values between matched records.
        
        Returns:
            Tuple of (mismatch_counts, mismatch_rates)
        """
        common_cols = self.normalizer.find_common_columns(table1, table2)
        common_cols.discard(key_col)  # Don't compare the key column
        
        mismatch_counts = {}
        mismatch_rates = {}
        
        # Get total matched records
        total_matched = self.conn.execute(f"""
            SELECT COUNT(*)
            FROM {table1} l
            INNER JOIN {table2} n ON l.{key_col} = n.{key_col}
        """).fetchone()[0]
        
        if total_matched == 0:
            return mismatch_counts, mismatch_rates
        
        for col in common_cols:
            try:
                # Count mismatches (handling nulls)
                mismatch_count = self.conn.execute(f"""
                    SELECT COUNT(*)
                    FROM {table1} l
                    INNER JOIN {table2} n ON l.{key_col} = n.{key_col}
                    WHERE CAST(COALESCE(CAST(l.{col} AS VARCHAR), '') AS VARCHAR) != 
                          CAST(COALESCE(CAST(n.{col} AS VARCHAR), '') AS VARCHAR)
                """).fetchone()[0]
                
                mismatch_counts[col] = mismatch_count
                mismatch_rates[col] = (mismatch_count / total_matched) * 100
                
            except Exception as e:
                logger.warning(f"Error comparing column {col}: {e}")
                continue
        
        return mismatch_counts, mismatch_rates
    
    def _compare_carrier_fields(self, table1: str, table2: str, key_col: str) -> Tuple[Dict[str, int], Dict[str, float]]:
        """
        Compare carrier claim fields with special handling for line-level columns.
        
        Returns:
            Tuple of (mismatch_counts, mismatch_rates)
        """
        common_cols = self.normalizer.find_common_columns(table1, table2)
        common_cols.discard(key_col)
        
        # Focus on key columns for comparison (not all 142)
        priority_cols = [
            'DESYNPUF_ID', 'CLM_FROM_DT', 'CLM_THRU_DT',
            'ICD9_DGNS_CD_1', 'ICD9_DGNS_CD_2',
            'PRF_PHYSN_NPI_1', 'TAX_NUM_1',
            'HCPCS_CD_1', 'HCPCS_CD_2',
            'LINE_NCH_PMT_AMT_1', 'LINE_ALOWD_CHRG_AMT_1'
        ]
        
        cols_to_check = [c for c in priority_cols if c in common_cols]
        
        mismatch_counts = {}
        mismatch_rates = {}
        
        total_matched = self.conn.execute(f"""
            SELECT COUNT(*)
            FROM {table1} l
            INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
        """).fetchone()[0]
        
        if total_matched == 0:
            return mismatch_counts, mismatch_rates
        
        for col in cols_to_check:
            try:
                mismatch_count = self.conn.execute(f"""
                    SELECT COUNT(*)
                    FROM {table1} l
                    INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
                    WHERE CAST(COALESCE(CAST(l.{col} AS VARCHAR), '') AS VARCHAR) != 
                          CAST(COALESCE(CAST(n.{col} AS VARCHAR), '') AS VARCHAR)
                """).fetchone()[0]
                
                mismatch_counts[col] = mismatch_count
                mismatch_rates[col] = (mismatch_count / total_matched) * 100
                
            except Exception as e:
                logger.warning(f"Error comparing column {col}: {e}")
                continue
        
        return mismatch_counts, mismatch_rates
    
    def _analyze_payments(self, table1: str, table2: str, key_col: str) -> Tuple[float, float, float, Dict[str, int]]:
        """
        Analyze payment differences between systems.
        
        Returns:
            Tuple of (total_legacy, total_newsys, total_delta, delta_distribution)
        """
        # Calculate total payments per claim (sum of LINE_NCH_PMT_AMT_1 through _13)
        payment_cols = [f"LINE_NCH_PMT_AMT_{i}" for i in range(1, 14)]
        payment_sum = " + ".join([f"COALESCE({c}, 0)" for c in payment_cols])
        
        # Total legacy payments
        total_legacy = self.conn.execute(f"""
            SELECT SUM({payment_sum}) FROM {table1}
        """).fetchone()[0] or 0.0
        
        # Total newsys payments
        total_newsys = self.conn.execute(f"""
            SELECT SUM({payment_sum}) FROM {table2}
        """).fetchone()[0] or 0.0
        
        total_delta = total_newsys - total_legacy
        
        # Distribution of deltas per claim (for matched claims)
        delta_dist_query = f"""
            WITH claim_payments AS (
                SELECT 
                    CAST(l.{key_col} AS VARCHAR) as clm_id,
                    ({payment_sum.replace('COALESCE(', 'COALESCE(l.')}) as legacy_payment,
                    ({payment_sum.replace('COALESCE(', 'COALESCE(n.')}) as newsys_payment
                FROM {table1} l
                INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
            ),
            deltas AS (
                SELECT 
                    clm_id,
                    newsys_payment - legacy_payment as delta
                FROM claim_payments
            )
            SELECT 
                CASE 
                    WHEN delta = 0 THEN 'exact_match'
                    WHEN ABS(delta) <= 1 THEN 'under_1'
                    WHEN ABS(delta) <= 10 THEN 'under_10'
                    WHEN ABS(delta) <= 100 THEN 'under_100'
                    WHEN ABS(delta) <= 1000 THEN 'under_1000'
                    ELSE 'over_1000'
                END as delta_bucket,
                COUNT(*) as cnt
            FROM deltas
            GROUP BY 1
        """
        
        delta_distribution = {}
        try:
            for row in self.conn.execute(delta_dist_query).fetchall():
                delta_distribution[row[0]] = row[1]
        except Exception as e:
            logger.warning(f"Error computing delta distribution: {e}")
        
        return total_legacy, total_newsys, total_delta, delta_distribution
    
    def _find_top_beneficiary_diffs(self, table1: str, table2: str, key_col: str, 
                                    limit: int = 100) -> List[Dict[str, Any]]:
        """Find beneficiaries with largest differences."""
        payment_cols = ['MEDREIMB_IP', 'MEDREIMB_OP', 'MEDREIMB_CAR']
        
        legacy_sum = " + ".join([f"COALESCE(l.{c}, 0)" for c in payment_cols])
        newsys_sum = " + ".join([f"COALESCE(n.{c}, 0)" for c in payment_cols])
        
        query = f"""
            SELECT 
                l.{key_col},
                ({legacy_sum}) as legacy_total,
                ({newsys_sum}) as newsys_total,
                ({newsys_sum}) - ({legacy_sum}) as delta
            FROM {table1} l
            INNER JOIN {table2} n ON l.{key_col} = n.{key_col}
            WHERE ({newsys_sum}) != ({legacy_sum})
            ORDER BY ABS(({newsys_sum}) - ({legacy_sum})) DESC
            LIMIT {limit}
        """
        
        results = []
        try:
            for row in self.conn.execute(query).fetchall():
                results.append({
                    'key': row[0],
                    'legacy_total': float(row[1]),
                    'newsys_total': float(row[2]),
                    'delta': float(row[3])
                })
        except Exception as e:
            logger.warning(f"Error finding top beneficiary diffs: {e}")
        
        return results
    
    def _find_top_payment_diffs(self, table1: str, table2: str, key_col: str,
                                limit: int = 100) -> List[Dict[str, Any]]:
        """Find claims with largest payment differences."""
        payment_cols = [f"LINE_NCH_PMT_AMT_{i}" for i in range(1, 14)]
        
        legacy_sum = " + ".join([f"COALESCE(l.{c}, 0)" for c in payment_cols])
        newsys_sum = " + ".join([f"COALESCE(n.{c}, 0)" for c in payment_cols])
        
        query = f"""
            SELECT 
                CAST(l.{key_col} AS VARCHAR) as clm_id,
                l.DESYNPUF_ID,
                l.CLM_FROM_DT,
                l.CLM_THRU_DT,
                ({legacy_sum}) as legacy_payment,
                ({newsys_sum}) as newsys_payment,
                ({newsys_sum}) - ({legacy_sum}) as delta
            FROM {table1} l
            INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
            WHERE ABS(({newsys_sum}) - ({legacy_sum})) > 0.01
            ORDER BY ABS(({newsys_sum}) - ({legacy_sum})) DESC
            LIMIT {limit}
        """
        
        results = []
        try:
            for row in self.conn.execute(query).fetchall():
                results.append({
                    'clm_id': row[0],
                    'beneficiary_id': row[1],
                    'clm_from_dt': row[2],
                    'clm_thru_dt': row[3],
                    'legacy_payment': float(row[4]),
                    'newsys_payment': float(row[5]),
                    'delta': float(row[6])
                })
        except Exception as e:
            logger.warning(f"Error finding top payment diffs: {e}")
        
        return results
    
    def _analyze_trends_by_year(self, table1: str, table2: str, key_col: str) -> Dict[str, Dict[str, Any]]:
        """Analyze differences by claim year."""
        payment_cols = [f"LINE_NCH_PMT_AMT_{i}" for i in range(1, 14)]
        payment_sum_l = " + ".join([f"COALESCE(l.{c}, 0)" for c in payment_cols])
        payment_sum_n = " + ".join([f"COALESCE(n.{c}, 0)" for c in payment_cols])
        
        query = f"""
            WITH yearly AS (
                SELECT 
                    CAST(FLOOR(l.CLM_THRU_DT / 10000) AS INTEGER) as claim_year,
                    COUNT(*) as claim_count,
                    SUM({payment_sum_l}) as legacy_total,
                    SUM({payment_sum_n}) as newsys_total,
                    SUM(ABS(({payment_sum_n}) - ({payment_sum_l}))) as total_abs_delta,
                    AVG(({payment_sum_n}) - ({payment_sum_l})) as avg_delta
                FROM {table1} l
                INNER JOIN {table2} n ON CAST(l.{key_col} AS VARCHAR) = CAST(n.{key_col} AS VARCHAR)
                GROUP BY 1
            )
            SELECT * FROM yearly
            WHERE claim_year BETWEEN 2008 AND 2010
            ORDER BY claim_year
        """
        
        trends = {}
        try:
            for row in self.conn.execute(query).fetchall():
                year = str(row[0])
                trends[year] = {
                    'claim_count': row[1],
                    'legacy_total': float(row[2]) if row[2] else 0.0,
                    'newsys_total': float(row[3]) if row[3] else 0.0,
                    'total_abs_delta': float(row[4]) if row[4] else 0.0,
                    'avg_delta': float(row[5]) if row[5] else 0.0
                }
        except Exception as e:
            logger.warning(f"Error analyzing yearly trends: {e}")
        
        return trends
    
    def get_all_results(self) -> List[ComparisonResult]:
        """Get all comparison results."""
        return self.results
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all comparisons."""
        summary = {
            'total_comparisons': len(self.results),
            'comparisons_with_errors': sum(1 for r in self.results if r.errors),
            'total_row_diff': sum(r.row_count_diff for r in self.results),
            'total_keys_only_legacy': sum(r.keys_only_in_legacy for r in self.results),
            'total_keys_only_newsys': sum(r.keys_only_in_newsys for r in self.results),
            'results': []
        }
        
        for r in self.results:
            summary['results'].append({
                'table_pair': r.table_pair,
                'row_diff': r.row_count_diff,
                'row_diff_pct': r.row_count_diff_pct,
                'keys_in_both': r.keys_in_both,
                'has_errors': bool(r.errors)
            })
        
        return summary


def create_comparator(conn: duckdb.DuckDBPyConnection,
                      config: Optional[Config] = None) -> DataComparator:
    """Factory function to create a comparator."""
    config = config or get_config()
    return DataComparator(conn, config)
