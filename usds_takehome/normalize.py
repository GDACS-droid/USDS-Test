"""
Data normalization module for claims comparison tool.

Handles type coercion, null handling, and data standardization
to enable fair comparisons between systems.
"""

import duckdb
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Set
import re

from .config import Config, get_config

logger = logging.getLogger(__name__)


class DataNormalizer:
    """Handles data normalization for comparison."""
    
    def __init__(self, conn: duckdb.DuckDBPyConnection, config: Config):
        """
        Initialize the normalizer.
        
        Args:
            conn: Active DuckDB connection
            config: Configuration object
        """
        self.conn = conn
        self.config = config
        self.normalization_log = []
    
    def get_table_columns(self, table_name: str) -> Dict[str, str]:
        """Get column names and types for a table."""
        try:
            result = self.conn.execute(f"DESCRIBE {table_name}").fetchall()
            return {row[0]: row[1] for row in result}
        except Exception as e:
            logger.error(f"Error getting columns for {table_name}: {e}")
            return {}
    
    def find_common_columns(self, table1: str, table2: str) -> Set[str]:
        """Find columns that exist in both tables."""
        cols1 = set(self.get_table_columns(table1).keys())
        cols2 = set(self.get_table_columns(table2).keys())
        common = cols1 & cols2
        
        only_in_t1 = cols1 - cols2
        only_in_t2 = cols2 - cols1
        
        if only_in_t1:
            logger.warning(f"Columns only in {table1}: {only_in_t1}")
            self.normalization_log.append({
                'type': 'schema_diff',
                'table': table1,
                'extra_columns': list(only_in_t1)
            })
        
        if only_in_t2:
            logger.warning(f"Columns only in {table2}: {only_in_t2}")
            self.normalization_log.append({
                'type': 'schema_diff', 
                'table': table2,
                'extra_columns': list(only_in_t2)
            })
        
        return common
    
    def detect_type_mismatches(self, table1: str, table2: str) -> List[Dict[str, Any]]:
        """Detect columns with different types between tables."""
        cols1 = self.get_table_columns(table1)
        cols2 = self.get_table_columns(table2)
        
        mismatches = []
        common_cols = set(cols1.keys()) & set(cols2.keys())
        
        for col in common_cols:
            type1 = cols1[col].upper()
            type2 = cols2[col].upper()
            
            # Normalize type names for comparison
            type1_norm = self._normalize_type_name(type1)
            type2_norm = self._normalize_type_name(type2)
            
            if type1_norm != type2_norm:
                mismatches.append({
                    'column': col,
                    'type_legacy': type1,
                    'type_newsys': type2,
                    'type_legacy_normalized': type1_norm,
                    'type_newsys_normalized': type2_norm
                })
                logger.info(f"Type mismatch in {col}: {type1} vs {type2}")
        
        return mismatches
    
    def _normalize_type_name(self, type_name: str) -> str:
        """Normalize DuckDB type names for comparison."""
        type_name = type_name.upper()
        
        # Group integer types
        if type_name in ('TINYINT', 'SMALLINT', 'INTEGER', 'INT', 'BIGINT', 'HUGEINT'):
            return 'INTEGER'
        
        # Group floating point types
        if type_name in ('FLOAT', 'REAL', 'DOUBLE', 'DECIMAL', 'NUMERIC'):
            return 'FLOAT'
        
        # Group string types
        if type_name in ('VARCHAR', 'TEXT', 'STRING', 'CHAR') or type_name.startswith('VARCHAR'):
            return 'STRING'
        
        return type_name
    
    def create_normalized_view(self, 
                               legacy_table: str, 
                               newsys_table: str,
                               key_columns: List[str],
                               suffix: str = "") -> tuple:
        """
        Create normalized views for comparison.
        
        Handles type coercion to ensure comparable columns.
        
        Args:
            legacy_table: Name of legacy table
            newsys_table: Name of new system table
            key_columns: List of key column names
            suffix: Optional suffix for view names
            
        Returns:
            Tuple of (legacy_view_name, newsys_view_name)
        """
        common_cols = self.find_common_columns(legacy_table, newsys_table)
        type_mismatches = self.detect_type_mismatches(legacy_table, newsys_table)
        
        legacy_cols = self.get_table_columns(legacy_table)
        newsys_cols = self.get_table_columns(newsys_table)
        
        # Build column expressions with type coercion
        legacy_select = []
        newsys_select = []
        
        for col in sorted(common_cols):
            legacy_type = legacy_cols.get(col, 'VARCHAR')
            newsys_type = newsys_cols.get(col, 'VARCHAR')
            
            # Find target type (prefer string for comparison safety)
            mismatch = next((m for m in type_mismatches if m['column'] == col), None)
            
            if mismatch:
                # Coerce both to VARCHAR for safe comparison
                legacy_select.append(f"CAST({col} AS VARCHAR) AS {col}")
                newsys_select.append(f"CAST({col} AS VARCHAR) AS {col}")
            else:
                legacy_select.append(col)
                newsys_select.append(col)
        
        # Create views
        legacy_view = f"norm_{legacy_table}{suffix}"
        newsys_view = f"norm_{newsys_table}{suffix}"
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {legacy_view} AS
            SELECT {', '.join(legacy_select)}
            FROM {legacy_table}
        """)
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {newsys_view} AS
            SELECT {', '.join(newsys_select)}
            FROM {newsys_table}
        """)
        
        logger.info(f"Created normalized views: {legacy_view}, {newsys_view}")
        
        self.normalization_log.append({
            'type': 'view_created',
            'legacy_view': legacy_view,
            'newsys_view': newsys_view,
            'common_columns': len(common_cols),
            'type_mismatches': len(type_mismatches)
        })
        
        return legacy_view, newsys_view
    
    def normalize_payment_amounts(self, table_name: str, payment_cols: List[str]) -> str:
        """
        Create a view with aggregated payment columns.
        
        Sums line-level amounts (e.g., LINE_NCH_PMT_AMT_1 through LINE_NCH_PMT_AMT_13)
        into a single total per claim.
        
        Args:
            table_name: Source table name
            payment_cols: Base names of payment columns (without suffixes)
            
        Returns:
            Name of created view
        """
        cols = self.get_table_columns(table_name)
        
        agg_expressions = []
        
        for base_col in payment_cols:
            # Find all matching columns (e.g., LINE_NCH_PMT_AMT_1 through _13)
            matching = [c for c in cols.keys() if c.startswith(base_col + "_")]
            
            if matching:
                # Sum all line amounts, coalescing nulls to 0
                coalesced = [f"COALESCE({c}, 0)" for c in sorted(matching)]
                agg_expressions.append(f"({' + '.join(coalesced)}) AS {base_col}_TOTAL")
        
        if not agg_expressions:
            logger.warning(f"No payment columns found matching patterns in {table_name}")
            return table_name
        
        view_name = f"{table_name}_payments"
        
        # Include key columns plus aggregated payments
        key_cols = self.config.columns.carrier_key + ['DESYNPUF_ID']
        date_cols = self.config.columns.carrier_date_cols
        
        select_cols = key_cols + date_cols + agg_expressions
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {view_name} AS
            SELECT {', '.join(select_cols)}
            FROM {table_name}
        """)
        
        logger.info(f"Created payment aggregation view: {view_name}")
        return view_name
    
    def extract_year_from_date(self, table_name: str, date_col: str) -> None:
        """
        Add a year column extracted from a YYYYMMDD integer date column.
        
        Args:
            table_name: Table to modify
            date_col: Name of date column in YYYYMMDD format
        """
        # DuckDB doesn't support ALTER TABLE ADD COLUMN for computed columns,
        # so we create a view instead
        view_name = f"{table_name}_with_year"
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {view_name} AS
            SELECT *,
                CAST(FLOOR({date_col} / 10000) AS INTEGER) AS {date_col}_YEAR
            FROM {table_name}
        """)
        
        logger.info(f"Created view with year extraction: {view_name}")
    
    def standardize_string_columns(self, table_name: str, string_cols: List[str]) -> str:
        """
        Create a view with standardized string columns (trimmed, uppercased).
        
        Args:
            table_name: Source table name
            string_cols: Columns to standardize
            
        Returns:
            Name of created view
        """
        cols = self.get_table_columns(table_name)
        
        select_parts = []
        for col in cols.keys():
            if col in string_cols:
                select_parts.append(f"UPPER(TRIM(COALESCE({col}, ''))) AS {col}")
            else:
                select_parts.append(col)
        
        view_name = f"{table_name}_std"
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {view_name} AS
            SELECT {', '.join(select_parts)}
            FROM {table_name}
        """)
        
        logger.info(f"Created standardized string view: {view_name}")
        return view_name
    
    def handle_null_variations(self, table_name: str) -> str:
        """
        Standardize null representations across systems.
        
        Handles cases where one system uses empty string and another uses NULL.
        
        Args:
            table_name: Source table name
            
        Returns:
            Name of created view
        """
        cols = self.get_table_columns(table_name)
        
        select_parts = []
        for col, dtype in cols.items():
            if 'VARCHAR' in dtype.upper() or 'TEXT' in dtype.upper():
                # Convert empty strings to NULL for consistency
                select_parts.append(f"NULLIF(TRIM({col}), '') AS {col}")
            else:
                select_parts.append(col)
        
        view_name = f"{table_name}_nullstd"
        
        self.conn.execute(f"""
            CREATE OR REPLACE VIEW {view_name} AS
            SELECT {', '.join(select_parts)}
            FROM {table_name}
        """)
        
        logger.info(f"Created null-standardized view: {view_name}")
        return view_name
    
    def get_normalization_summary(self) -> Dict[str, Any]:
        """Get summary of all normalization operations performed."""
        return {
            'operations': self.normalization_log,
            'total_operations': len(self.normalization_log),
            'schema_diffs': len([l for l in self.normalization_log if l['type'] == 'schema_diff']),
            'views_created': len([l for l in self.normalization_log if l['type'] == 'view_created'])
        }


def create_normalizer(conn: duckdb.DuckDBPyConnection, 
                      config: Optional[Config] = None) -> DataNormalizer:
    """Factory function to create a normalizer."""
    config = config or get_config()
    return DataNormalizer(conn, config)
